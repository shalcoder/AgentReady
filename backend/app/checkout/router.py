"""
Checkout & Payment API Router
POST /api/v1/checkout/propose   — Submit order proposal to governance
POST /api/v1/checkout/execute   — Execute approved proposal via Payment Gate
GET  /api/v1/orders/{id}        — Order status + payment status
GET  /api/v1/orders/{id}/payments — Payments for order
GET  /api/v1/audit              — Audit event stream
GET  /api/v1/audit/verify       — Verify audit chain integrity
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import AuditService
from app.dependencies import get_db
from app.governance.engine import GovernanceDecision, GovernanceEngine, OrderProposal
from app.models import Authorization, Order, Payment

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["Checkout & Payment"])


class ProposeCheckoutRequest(BaseModel):
    journey_id: str
    variant_id: str
    quantity: int
    expected_amount_minor: int
    currency: str = "INR"
    authorization_id: str
    merchant_id: str
    buyer_type: str = "individual"
    discount_minor: int = 0


class ExecuteCheckoutRequest(BaseModel):
    journey_id: str
    authorization_id: str
    proposal: Optional[dict] = None


@router.post("/checkout/propose")
async def propose_checkout(body: ProposeCheckoutRequest, db: AsyncSession = Depends(get_db)):
    """
    Submit an order proposal to the 12-check Governance Engine.
    Returns governance decision with all check results.
    """
    audit = AuditService(db)

    # Build OrderProposal
    idempotency_key = f"journey:{body.journey_id}:variant:{body.variant_id}:qty:{body.quantity}:amount:{body.expected_amount_minor}"
    try:
        proposal = OrderProposal(
            journey_id=body.journey_id,
            merchant_id=body.merchant_id,
            authorization_id=body.authorization_id,
            variant_id=body.variant_id,
            quantity=body.quantity,
            unit_price_minor=body.expected_amount_minor // body.quantity,
            total_amount_minor=body.expected_amount_minor,
            currency=body.currency,
            buyer_type=body.buyer_type,
            discount_minor=body.discount_minor,
            idempotency_key=idempotency_key,
        )
    except Exception as exc:
        raise HTTPException(400, f"SCHEMA_INVALID: {exc}")

    # Fetch authorization
    auth = await db.get(Authorization, body.authorization_id)
    if not auth:
        raise HTTPException(404, "Authorization not found")

    engine = GovernanceEngine(db, audit)
    decision: GovernanceDecision = await engine.evaluate(proposal, auth, body.merchant_id)

    # Audit the governance decision
    await audit.record(
        "GOVERNANCE_DECISION_RETURNED", "checkout_api",
        {"decision": decision.decision, "reason": decision.reason},
        journey_id=body.journey_id,
    )
    await db.commit()

    checks_dict = {c.name: c.result for c in decision.checks}
    if decision.decision == "ALLOW":
        return {
            "decision": "ALLOW",
            "proposal_id": idempotency_key,
            "idempotency_key": idempotency_key,
            "checks": checks_dict,
            "proposal": proposal.model_dump(),
        }
    else:
        resp = {"decision": "DENY", "reason": decision.reason, "checks": checks_dict}
        if decision.existing_order_id:
            resp["existing_order_id"] = decision.existing_order_id
        return resp


@router.post("/checkout/execute")
async def execute_checkout(body: ExecuteCheckoutRequest, db: AsyncSession = Depends(get_db)):
    """
    Execute an approved order proposal through the Payment Gate.
    Returns Razorpay order_id and payment status.
    """
    from app.payment.gate import PaymentGate
    from app.payment.razorpay_adapter import RazorpayAdapter
    from app.config import settings
    from app.governance.engine import GovernanceDecision, GovernanceCheck, OrderProposal

    if not body.proposal:
        raise HTTPException(400, "proposal required")

    try:
        proposal = OrderProposal(**body.proposal)
    except Exception as exc:
        raise HTTPException(400, f"Invalid proposal: {exc}")

    # Re-run governance before payment (double verification)
    auth = await db.get(Authorization, body.authorization_id)
    if not auth:
        raise HTTPException(404, "Authorization not found")

    audit = AuditService(db)
    engine = GovernanceEngine(db, audit)
    decision = await engine.evaluate(proposal, auth, proposal.merchant_id)

    if decision.decision != "ALLOW":
        raise HTTPException(403, f"Governance DENY: {decision.reason}")

    razorpay = RazorpayAdapter()
    gate = PaymentGate(db, razorpay, audit)
    result = await gate.execute(proposal, decision)

    return {
        "status": result.status,
        "order_id": result.order_id,
        "razorpay_order_id": result.razorpay_order_id,
        "error": result.error,
    }


@router.get("/orders/{order_id}")
async def get_order(order_id: str, db: AsyncSession = Depends(get_db)):
    order = await db.get(Order, order_id)
    if not order:
        raise HTTPException(404, "Order not found")
    return {
        "order_id": order.id,
        "journey_id": order.journey_id,
        "variant_id": order.variant_id,
        "quantity": order.quantity,
        "unit_price_minor": order.unit_price_minor,
        "total_amount_minor": order.total_amount_minor,
        "currency": order.currency,
        "razorpay_order_id": order.razorpay_order_id,
        "status": order.status,
        "created_at": order.created_at.isoformat() if order.created_at else None,
    }


@router.get("/orders/{order_id}/payments")
async def get_order_payments(order_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Payment).where(Payment.order_id == order_id))
    payments = result.scalars().all()
    return {
        "order_id": order_id,
        "payments": [
            {
                "payment_id": p.id,
                "razorpay_payment_id": p.razorpay_payment_id,
                "amount_minor": p.amount_minor,
                "status": p.status,
                "method": p.method,
                "webhook_received": p.webhook_received,
            }
            for p in payments
        ],
    }


@router.get("/audit")
async def get_audit_events(
    limit: int = 100, offset: int = 0, db: AsyncSession = Depends(get_db)
):
    audit = AuditService(db)
    events = await audit.get_all_events(limit=limit, offset=offset)
    return {
        "events": [
            {
                "id": e.id,
                "sequence": e.sequence,
                "event_type": e.event_type,
                "actor": e.actor,
                "journey_id": e.journey_id,
                "order_id": e.order_id,
                "payload": e.payload_json,
                "event_hash": e.event_hash,
                "previous_hash": e.previous_hash,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in events
        ]
    }


@router.get("/audit/verify")
async def verify_audit_chain(db: AsyncSession = Depends(get_db)):
    """Verify entire audit chain integrity. Returns {valid: bool, error: str|null}."""
    audit = AuditService(db)
    valid, error = await audit.verify_chain()
    return {"valid": valid, "error": error}
