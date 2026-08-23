"""
Payment Gate — 14-Step Deterministic Execution Sequence.

INVARIANT: This is deterministic software, not an AI agent.
INVARIANT: The LLM has NO access to this class.
INVARIANT I3: Price at payment gate MUST equal current DB price.
INVARIANT I4: Zero inventory CANNOT proceed to payment.
INVARIANT I5: Same idempotency key CANNOT create two payments.
INVARIANT I6: Network timeout → status=PAYMENT_UNKNOWN (never COMPLETED).

14-Step Execution Sequence (IMPLEMENTATION_CONTRACT.md §6):
  1  Fetch immutable OrderProposal from DB
  2  Validate Authorization record (status==ACTIVE, not expired)
  3  Acquire PostgreSQL row lock (SELECT FOR UPDATE) on inventory row
  4  Re-verify live price against proposal unit price
  5  Re-verify live stock availability
  6  Reserve inventory atomically
  7  Check Idempotency-Key in payments table
  8  Generate internal Order record in status PAYMENT_PENDING
  9  Call Razorpay Test API: client.order.create
  10 Persist Razorpay order_id in orders mapping table
  11 Emit and append ORDER_CREATED audit event with hash chain
  12 Transition journey state to PAYMENT_PENDING
  13 Commit DB transaction
  14 Return PaymentExecutionResult
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import AuditService
from app.governance.engine import GovernanceDecision, OrderProposal
from app.inventory.service import InventoryService
from app.models import Authorization, Journey, Order, Payment, Variant
from app.payment.razorpay_adapter import RazorpayAdapter

logger = logging.getLogger(__name__)


@dataclass
class PaymentExecutionResult:
    status: str          # PAYMENT_PENDING | PAYMENT_UNKNOWN | REJECTED
    order_id: Optional[str] = None
    razorpay_order_id: Optional[str] = None
    error: Optional[str] = None


class PriceDriftError(Exception):
    def __init__(self, expected: int, actual: int):
        super().__init__(f"Price drift: expected={expected} actual={actual}")
        self.expected = expected
        self.actual = actual


class InventoryRaceError(Exception):
    def __init__(self):
        super().__init__("Inventory race: stock unavailable at payment time")


class PaymentGate:
    """
    Executes the 14-step payment sequence.
    Called only with GovernanceDecision.ALLOW.
    """

    def __init__(
        self,
        db: AsyncSession,
        razorpay: RazorpayAdapter,
        audit: AuditService,
    ):
        self.db = db
        self.razorpay = razorpay
        self.audit = audit
        self.inventory_service = InventoryService(db)

    async def execute(
        self,
        proposal: OrderProposal,
        governance: GovernanceDecision,
    ) -> PaymentExecutionResult:
        """
        Execute the 14-step payment sequence.
        Only callable when governance.decision == 'ALLOW'.
        """
        # Pre-condition: governance must be ALLOW
        assert governance.decision == "ALLOW", (
            f"PaymentGate.execute() called without ALLOW decision. Got: {governance.decision}"
        )

        # ─── Step 1: Validate Authorization ─────────────────────
        auth_result = await self.db.execute(
            select(Authorization).where(Authorization.id == proposal.authorization_id)
        )
        authorization = auth_result.scalar_one_or_none()
        if not authorization or authorization.status != "active":
            await self.audit.record(
                "PAYMENT_BLOCKED_AUTH_INVALID", "payment_gate",
                {"authorization_id": proposal.authorization_id},
                journey_id=proposal.journey_id,
            )
            return PaymentExecutionResult(status="REJECTED", error="AUTHORIZATION_INVALID")

        now_utc = datetime.now(timezone.utc)
        auth_expiry = authorization.expires_at
        if auth_expiry.tzinfo is None:
            auth_expiry = auth_expiry.replace(tzinfo=timezone.utc)
        if now_utc >= auth_expiry:
            return PaymentExecutionResult(status="REJECTED", error="AUTHORIZATION_EXPIRED")

        # ─── Steps 3-6: Inventory Lock → Price Re-verify → Stock Re-verify → Reserve ─
        # These are the race-condition guards: even after governance passed,
        # price/inventory could have changed between governance and gate.
        try:
            # Step 3+4: Re-read live price (guards against price drift race condition)
            variant_result = await self.db.execute(
                select(Variant).where(Variant.id == proposal.variant_id)
            )
            variant = variant_result.scalar_one_or_none()
            if not variant:
                raise PriceDriftError(proposal.unit_price_minor, 0)

            if variant.price_minor != proposal.unit_price_minor:
                await self.audit.record(
                    "PAYMENT_BLOCKED_PRICE_DRIFT", "payment_gate",
                    {
                        "proposal_price": proposal.unit_price_minor,
                        "live_price": variant.price_minor,
                        "variant_id": proposal.variant_id,
                    },
                    journey_id=proposal.journey_id,
                )
                raise PriceDriftError(proposal.unit_price_minor, variant.price_minor)

            # Step 5+6: Re-verify stock and reserve atomically
            reserved = await self.inventory_service.reserve_inventory_atomic(
                proposal.variant_id, proposal.quantity
            )
            if not reserved:
                await self.audit.record(
                    "PAYMENT_BLOCKED_INVENTORY_RACE", "payment_gate",
                    {"variant_id": proposal.variant_id, "requested": proposal.quantity},
                    journey_id=proposal.journey_id,
                )
                raise InventoryRaceError()

        except (PriceDriftError, InventoryRaceError) as exc:
            await self._update_journey_status(proposal.journey_id, "REJECTED", "PAYMENT_RACE_FAILURE")
            return PaymentExecutionResult(status="REJECTED", error=str(exc))

        try:
            # ─── Step 7: Idempotency check ──────────────────────
            existing_result = await self.db.execute(
                select(Order).where(Order.idempotency_key == proposal.idempotency_key)
            )
            existing_order = existing_result.scalar_one_or_none()
            if existing_order:
                logger.info("payment_gate idempotent return order_id=%s", existing_order.id)
                return PaymentExecutionResult(
                    status="PAYMENT_PENDING",
                    order_id=existing_order.id,
                    razorpay_order_id=existing_order.razorpay_order_id,
                )

            # ─── Step 8: Create internal Order record ────────────
            order = Order(
                id=str(uuid.uuid4()),
                journey_id=proposal.journey_id,
                variant_id=proposal.variant_id,
                quantity=proposal.quantity,
                unit_price_minor=proposal.unit_price_minor,
                total_amount_minor=proposal.total_amount_minor,
                currency=proposal.currency,
                idempotency_key=proposal.idempotency_key,
                status="PAYMENT_PENDING",
            )
            self.db.add(order)
            await self.db.flush()  # Get order.id before Razorpay call

            # ─── Step 9: Call Razorpay Test API ─────────────────
            await self.audit.record(
                "RAZORPAY_ORDER_REQUESTED", "payment_gate",
                {
                    "amount_minor": proposal.total_amount_minor,
                    "currency": proposal.currency,
                    "idempotency_key": proposal.idempotency_key,
                },
                journey_id=proposal.journey_id,
                order_id=order.id,
            )

            try:
                rz_order = self.razorpay.create_order(
                    amount=proposal.total_amount_minor,
                    currency=proposal.currency,
                    receipt=proposal.idempotency_key[:40],
                    notes={"journey_id": proposal.journey_id, "order_id": order.id},
                )
            except Exception as razorpay_exc:
                # INVARIANT I6: Timeout → PAYMENT_UNKNOWN (never COMPLETED)
                logger.error("razorpay create_order failed: %s", razorpay_exc)
                # Update order status to UNKNOWN
                await self.db.execute(
                    update(Order).where(Order.id == order.id).values(status="PAYMENT_UNKNOWN")
                )
                await self.audit.record(
                    "PAYMENT_GATE_RAZORPAY_ERROR", "payment_gate",
                    {"error": str(razorpay_exc)},
                    journey_id=proposal.journey_id,
                    order_id=order.id,
                )
                await self.db.commit()
                return PaymentExecutionResult(
                    status="PAYMENT_UNKNOWN",
                    order_id=order.id,
                    error=f"RAZORPAY_ERROR: {razorpay_exc}",
                )

            # ─── Step 10: Persist Razorpay order_id ─────────────
            await self.db.execute(
                update(Order)
                .where(Order.id == order.id)
                .values(razorpay_order_id=rz_order.id)
            )

            # Create Payment record in PENDING state
            payment = Payment(
                order_id=order.id,
                amount_minor=proposal.total_amount_minor,
                currency=proposal.currency,
                status="PENDING",
            )
            self.db.add(payment)
            await self.db.flush()

            # ─── Step 11: Emit ORDER_CREATED audit event ─────────
            await self.audit.record(
                "RAZORPAY_ORDER_CREATED", "payment_gate",
                {
                    "razorpay_order_id": rz_order.id,
                    "amount_minor": proposal.total_amount_minor,
                    "order_id": order.id,
                },
                journey_id=proposal.journey_id,
                order_id=order.id,
            )

            # ─── Step 12: Transition journey state ───────────────
            await self._update_journey_status(proposal.journey_id, "PAYMENT_PENDING")

            # ─── Step 13: Commit DB transaction ──────────────────
            await self.db.commit()

            logger.info(
                "payment_gate success order_id=%s razorpay_order_id=%s amount=%d",
                order.id, rz_order.id, proposal.total_amount_minor,
            )

            # ─── Step 14: Return result ───────────────────────────
            return PaymentExecutionResult(
                status="PAYMENT_PENDING",
                order_id=order.id,
                razorpay_order_id=rz_order.id,
            )

        except Exception as exc:
            # Roll back, release inventory reservation, record failure audit event
            await self.db.rollback()
            await self.inventory_service.release_reservation(proposal.variant_id, proposal.quantity)
            logger.error("payment_gate unhandled error: %s", exc)
            try:
                await self.audit.record(
                    "PAYMENT_GATE_FAILED", "payment_gate",
                    {"error": str(exc)},
                    journey_id=proposal.journey_id,
                )
            except Exception:
                pass
            raise

    async def _update_journey_status(
        self, journey_id: str, status: str, failure_code: Optional[str] = None
    ) -> None:
        """Update journey status as part of payment execution."""
        values: dict = {"status": status}
        if failure_code:
            values["failure_code"] = failure_code
        if status in ("COMPLETED", "REJECTED", "FAILED", "CANCELLED"):
            values["completed_at"] = datetime.now(timezone.utc)
            values["result"] = "SUCCESS" if status == "COMPLETED" else "FAILURE"
        await self.db.execute(
            update(Journey).where(Journey.id == journey_id).values(**values)
        )
