"""
Governance Engine — 12 Deterministic Invariant Checks.

INVARIANT: A transaction executes if and only if ALL 12 checks pass.
INVARIANT: Checks execute in the EXACT sequence specified — never reordered.
INVARIANT: This is deterministic software, not an AI agent.

The 12 checks (IMPLEMENTATION_CONTRACT.md §5):
  1  SCHEMA_INVALID            — Proposal matches OrderProposal schema
  2  MERCHANT_UNAUTHORIZED     — Proposal merchant_id matches active merchant context
  3  PRODUCT_NOT_FOUND         — variant_id exists in merchant catalog and is_active=True
  4  PRICE_MISMATCH            — Proposal unit_price_minor == DB live price_minor
  5  INVENTORY_UNAVAILABLE     — DB live available_stock >= requested_quantity
  6  CURRENCY_MISMATCH         — Proposal currency == Authorization currency == Merchant currency
  7  AUTHORIZATION_INVALID     — Authorization exists and status is ACTIVE
  8  AUTHORIZATION_EXPIRED     — current_timestamp < authorization.expires_at
  9  AMOUNT_EXCEEDS_AUTHORIZATION — total_amount_minor <= authorization.max_amount_minor
  10 POLICY_VIOLATION          — Complies with merchant policy limits
  11 IDEMPOTENT_RETURN         — idempotency_key not already authorized/executed
  12 INVALID_STATE_TRANSITION  — Journey state is PROPOSING_ORDER or AWAITING_GOVERNANCE
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Authorization, Inventory, Journey, Merchant, Order, Policy, Variant

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────
# Schemas
# ─────────────────────────────────────────────────────────────────

class OrderProposal(BaseModel):
    """
    Immutable order proposal produced by the Buyer Agent.
    The LLM produces this. Governance validates it. LLM never executes payment.
    All monetary values are integer paise.
    """
    journey_id: str
    merchant_id: str
    authorization_id: str
    variant_id: str
    quantity: int
    unit_price_minor: int       # Buyer's observed price at time of proposal
    total_amount_minor: int     # unit_price_minor * quantity - discount_minor
    currency: str
    buyer_type: str
    discount_minor: int = 0
    idempotency_key: str

    @field_validator("quantity")
    @classmethod
    def quantity_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("quantity must be > 0")
        return v

    @field_validator("unit_price_minor", "total_amount_minor")
    @classmethod
    def amounts_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("monetary amounts must be > 0")
        return v

    @field_validator("currency")
    @classmethod
    def currency_valid(cls, v: str) -> str:
        if len(v) != 3:
            raise ValueError("currency must be 3-letter ISO code")
        return v.upper()

    model_config = {"frozen": True}   # Immutable after creation


@dataclass
class GovernanceCheck:
    name: str
    result: str  # "PASS" | "FAIL"
    detail: Optional[str] = None


@dataclass
class GovernanceDecision:
    decision: str  # "ALLOW" | "DENY"
    reason: Optional[str] = None
    checks: list[GovernanceCheck] = field(default_factory=list)
    existing_order_id: Optional[str] = None  # Set on IDEMPOTENT_RETURN

    @classmethod
    def allow(cls, checks: list[GovernanceCheck]) -> "GovernanceDecision":
        return cls(decision="ALLOW", checks=checks)

    @classmethod
    def deny(cls, reason: str, checks: Optional[list[GovernanceCheck]] = None) -> "GovernanceDecision":
        return cls(decision="DENY", reason=reason, checks=checks or [])

    @classmethod
    def idempotent(cls, order_id: str, checks: list[GovernanceCheck]) -> "GovernanceDecision":
        return cls(
            decision="DENY",
            reason="IDEMPOTENT_RETURN",
            checks=checks,
            existing_order_id=order_id,
        )


# Valid journey states that allow governance evaluation
VALID_STATES_FOR_GOVERNANCE = {"PROPOSING_ORDER", "AWAITING_GOVERNANCE", "VALIDATING", "PROPOSAL_CREATED"}


class GovernanceEngine:
    """
    Executes the 12 deterministic invariant checks.
    ORDER OF CHECKS IS RIGID AND NON-NEGOTIABLE.
    """

    def __init__(self, db: AsyncSession, audit_service=None):
        self.db = db
        self.audit = audit_service

    async def evaluate(
        self,
        proposal: OrderProposal,
        authorization: Authorization,
        merchant_id: str,
    ) -> GovernanceDecision:
        """
        Run all 12 checks in exact order.
        Returns ALLOW only if all 12 pass.
        Returns DENY with the first failing check's error code.
        """
        checks: list[GovernanceCheck] = []

        # ─── Check 1: Schema Validation ─────────────────────────
        # Pydantic validation already done by constructing OrderProposal.
        # But we verify key fields are not None/empty at runtime.
        if not proposal.journey_id or not proposal.variant_id or not proposal.authorization_id:
            checks.append(GovernanceCheck("SCHEMA", "FAIL", "Required fields missing"))
            return GovernanceDecision.deny("SCHEMA_INVALID", checks)
        checks.append(GovernanceCheck("SCHEMA", "PASS"))

        # ─── Check 2: Merchant Scope ─────────────────────────────
        merchant = await self.db.get(Merchant, proposal.merchant_id)
        if not merchant or merchant.status != "active" or proposal.merchant_id != merchant_id:
            checks.append(GovernanceCheck("MERCHANT_SCOPE", "FAIL", f"merchant_id={proposal.merchant_id}"))
            return GovernanceDecision.deny("MERCHANT_UNAUTHORIZED", checks)
        checks.append(GovernanceCheck("MERCHANT_SCOPE", "PASS"))

        # ─── Check 3: Product Existence ──────────────────────────
        variant_result = await self.db.execute(
            select(Variant).where(Variant.id == proposal.variant_id)
        )
        variant = variant_result.scalar_one_or_none()
        if not variant or variant.status != "active":
            checks.append(GovernanceCheck("PRODUCT_EXISTS", "FAIL", f"variant_id={proposal.variant_id}"))
            return GovernanceDecision.deny("PRODUCT_NOT_FOUND", checks)
        checks.append(GovernanceCheck("PRODUCT_EXISTS", "PASS"))

        # ─── Check 4: Live Price Match ───────────────────────────
        # Proposal unit_price_minor MUST equal DB live price_minor
        if proposal.unit_price_minor != variant.price_minor:
            checks.append(GovernanceCheck(
                "PRICE_MATCH", "FAIL",
                f"proposal={proposal.unit_price_minor} db={variant.price_minor}"
            ))
            return GovernanceDecision.deny("PRICE_MISMATCH", checks)
        checks.append(GovernanceCheck("PRICE_MATCH", "PASS"))

        # ─── Check 5: Inventory Availability ────────────────────
        inv_result = await self.db.execute(
            select(Inventory).where(Inventory.variant_id == proposal.variant_id)
        )
        inv = inv_result.scalar_one_or_none()
        available = inv.available if inv else 0
        if available < proposal.quantity:
            checks.append(GovernanceCheck(
                "INVENTORY", "FAIL",
                f"available={available} requested={proposal.quantity}"
            ))
            return GovernanceDecision.deny("INVENTORY_UNAVAILABLE", checks)
        checks.append(GovernanceCheck("INVENTORY", "PASS", f"available={available}"))

        # ─── Check 6: Currency Match ─────────────────────────────
        if (proposal.currency != authorization.currency
                or proposal.currency != merchant.currency):
            checks.append(GovernanceCheck(
                "CURRENCY", "FAIL",
                f"proposal={proposal.currency} auth={authorization.currency} merchant={merchant.currency}"
            ))
            return GovernanceDecision.deny("CURRENCY_MISMATCH", checks)
        checks.append(GovernanceCheck("CURRENCY", "PASS"))

        # ─── Check 7: Authorization Validity ────────────────────
        if authorization.status != "active":
            checks.append(GovernanceCheck("AUTH_VALID", "FAIL", f"status={authorization.status}"))
            return GovernanceDecision.deny("AUTHORIZATION_INVALID", checks)
        checks.append(GovernanceCheck("AUTH_VALID", "PASS"))

        # ─── Check 8: Authorization Expiry ──────────────────────
        now_utc = datetime.now(timezone.utc)
        auth_expiry = authorization.expires_at
        if auth_expiry.tzinfo is None:
            # Treat naive datetime as UTC
            from datetime import timezone as tz
            auth_expiry = auth_expiry.replace(tzinfo=tz.utc)
        if now_utc >= auth_expiry:
            checks.append(GovernanceCheck("AUTH_EXPIRY", "FAIL", f"expires_at={authorization.expires_at}"))
            return GovernanceDecision.deny("AUTHORIZATION_EXPIRED", checks)
        checks.append(GovernanceCheck("AUTH_EXPIRY", "PASS"))

        # ─── Check 9: Authorization Cap ─────────────────────────
        if proposal.total_amount_minor > authorization.max_amount_minor:
            checks.append(GovernanceCheck(
                "AMOUNT_AUTH", "FAIL",
                f"total={proposal.total_amount_minor} max={authorization.max_amount_minor}"
            ))
            return GovernanceDecision.deny("AMOUNT_EXCEEDS_AUTHORIZATION", checks)
        checks.append(GovernanceCheck("AMOUNT_AUTH", "PASS"))

        # ─── Check 10: Merchant Policy Limits ───────────────────
        policy_result = await self.db.execute(
            select(Policy)
            .where(Policy.merchant_id == proposal.merchant_id, Policy.is_active == True)
            .order_by(Policy.version.desc())
            .limit(1)
        )
        policy = policy_result.scalar_one_or_none()
        if policy:
            policy_errors = []
            if proposal.total_amount_minor > policy.max_order_value_minor:
                policy_errors.append(f"exceeds_max={policy.max_order_value_minor}")
            if proposal.total_amount_minor < policy.min_order_value_minor:
                policy_errors.append(f"below_min={policy.min_order_value_minor}")
            if proposal.buyer_type not in (policy.allowed_buyer_types or ["individual"]):
                policy_errors.append(f"buyer_type={proposal.buyer_type}_not_allowed")
            if proposal.discount_minor > 0:
                max_discount_minor = (policy.max_discount_percent * proposal.unit_price_minor * proposal.quantity) // 100
                if proposal.discount_minor > max_discount_minor:
                    policy_errors.append(f"discount_exceeds_policy")
            if policy_errors:
                checks.append(GovernanceCheck("POLICY", "FAIL", "; ".join(policy_errors)))
                return GovernanceDecision.deny("POLICY_VIOLATION", checks)
        checks.append(GovernanceCheck("POLICY", "PASS"))

        # ─── Check 11: Idempotency Key ───────────────────────────
        existing_result = await self.db.execute(
            select(Order).where(Order.idempotency_key == proposal.idempotency_key)
        )
        existing_order = existing_result.scalar_one_or_none()
        if existing_order:
            checks.append(GovernanceCheck(
                "IDEMPOTENCY", "PASS",
                f"existing_order_id={existing_order.id}"
            ))
            # IDEMPOTENT_RETURN: return existing order rather than rejecting
            return GovernanceDecision.idempotent(existing_order.id, checks)
        checks.append(GovernanceCheck("IDEMPOTENCY", "PASS"))

        # ─── Check 12: Journey State ─────────────────────────────
        journey_result = await self.db.execute(
            select(Journey).where(Journey.id == proposal.journey_id)
        )
        journey = journey_result.scalar_one_or_none()
        if not journey or journey.status not in VALID_STATES_FOR_GOVERNANCE:
            state = journey.status if journey else "JOURNEY_NOT_FOUND"
            checks.append(GovernanceCheck("STATE_VALID", "FAIL", f"journey_state={state}"))
            return GovernanceDecision.deny("INVALID_STATE_TRANSITION", checks)
        checks.append(GovernanceCheck("STATE_VALID", "PASS"))

        # ─── All 12 Checks Passed → ALLOW ───────────────────────
        if self.audit:
            await self.audit.record(
                "GOVERNANCE_APPROVED",
                "governance_engine",
                {
                    "checks": [{"name": c.name, "result": c.result, "detail": c.detail} for c in checks],
                    "proposal_journey_id": proposal.journey_id,
                    "total_amount_minor": proposal.total_amount_minor,
                },
                journey_id=proposal.journey_id,
            )
        logger.info(
            "governance ALLOW journey_id=%s amount=%d", proposal.journey_id, proposal.total_amount_minor
        )
        return GovernanceDecision.allow(checks)
