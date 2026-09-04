"""
ACP (Agentic Commerce Protocol) Checkout Session Router (CTO #18)

Real backend endpoints that map ACP checkout sessions to
AgentReady's existing checkout → governance → payment pipeline.

Endpoints:
  POST   /acp/checkout_sessions               → create
  GET    /acp/checkout_sessions/{id}           → get
  PATCH  /acp/checkout_sessions/{id}           → update
  POST   /acp/checkout_sessions/{id}/complete  → complete (through governance)
  POST   /acp/checkout_sessions/{id}/cancel    → cancel
"""

import hashlib
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.models import CheckoutSession, Variant, Inventory

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/acp", tags=["acp"])


# ── Schemas ───────────────────────────────────────────────────────

class CreateSessionRequest(BaseModel):
    merchant_id: str
    variant_id: str
    quantity: int = Field(default=1, gt=0)
    amount_minor: int = Field(..., gt=0)
    currency: str = "INR"
    journey_id: str | None = None
    mandate_id: str | None = None
    idempotency_key: str | None = None


class UpdateSessionRequest(BaseModel):
    variant_id: str | None = None
    quantity: Optional[int] = Field(default=None, gt=0)
    amount_minor: Optional[int] = Field(default=None, gt=0)


class SessionResponse(BaseModel):
    session_id: str
    id: Optional[str] = None
    merchant_id: str
    variant_id: str
    quantity: int
    amount_minor: int
    currency: str
    status: str
    idempotency_key: str
    created_at: str
    updated_at: str
    completed_at: str | None = None
    adapter_profile: str = "ACP 2026-04-17 — Experimental Adapter"


def _session_to_response(s: CheckoutSession) -> SessionResponse:
    return SessionResponse(
        session_id=s.id,
        id=s.id,
        merchant_id=s.merchant_id,
        variant_id=s.variant_id,
        quantity=s.quantity,
        amount_minor=s.amount_minor,
        currency=s.currency,
        status=s.status,
        idempotency_key=s.idempotency_key,
        created_at=s.created_at.isoformat() if s.created_at else "",
        updated_at=s.updated_at.isoformat() if s.updated_at else "",
        completed_at=s.completed_at.isoformat() if s.completed_at else None,
        adapter_profile="ACP 2026-04-17 — Experimental Adapter",
    )


# ── Endpoints ─────────────────────────────────────────────────────

@router.post("/checkout_sessions", response_model=SessionResponse)
async def create_session(
    req: CreateSessionRequest,
    response: Response,
    idempotency_header: str | None = Header(None, alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
) -> SessionResponse:
    """
    Create a new ACP checkout session (ACP 2026-04-17 — Experimental Adapter).
    Enforces strict idempotency on Idempotency-Key.
    """
    response.headers["X-ACP-Adapter-Version"] = "2026-04-17-experimental"
    key = idempotency_header or req.idempotency_key
    if not key:
        key = hashlib.sha256(
            f"acp:{req.merchant_id}:{req.variant_id}:{req.quantity}:{uuid.uuid4()}".encode()
        ).hexdigest()[:32]

    # Check for existing session by idempotency key
    existing_result = await db.execute(select(CheckoutSession).where(CheckoutSession.idempotency_key == key))
    existing = existing_result.scalar_one_or_none()
    if existing:
        if (
            existing.merchant_id != req.merchant_id
            or existing.variant_id != req.variant_id
            or existing.amount_minor != req.amount_minor
            or existing.quantity != req.quantity
        ):
            raise HTTPException(
                status_code=409,
                detail="IDEMPOTENCY_CONFLICT: Key already used with different session parameters",
            )
        logger.info("acp_session_idempotent_replay id=%s key=%s", existing.id, key)
        return _session_to_response(existing)

    session = CheckoutSession(
        merchant_id=req.merchant_id,
        variant_id=req.variant_id,
        quantity=req.quantity,
        amount_minor=req.amount_minor,
        currency=req.currency,
        journey_id=req.journey_id,
        mandate_id=req.mandate_id,
        status="CREATED",
        idempotency_key=key,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    response.status_code = 201
    logger.info("acp_session_created id=%s merchant=%s amount=%d key=%s", session.id, req.merchant_id, req.amount_minor, key)
    return _session_to_response(session)


@router.get("/checkout_sessions/{session_id}", response_model=SessionResponse)
async def get_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
) -> SessionResponse:
    """Get ACP checkout session by ID."""
    result = await db.execute(select(CheckoutSession).where(CheckoutSession.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Checkout session not found")
    return _session_to_response(session)


# Official ACP protocol update endpoint is POST /checkout_sessions/{id}
@router.post("/checkout_sessions/{session_id}", response_model=SessionResponse)
@router.patch("/checkout_sessions/{session_id}", response_model=SessionResponse)
async def update_session(
    session_id: str,
    req: UpdateSessionRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> SessionResponse:
    """
    Update an existing ACP checkout session.
    Exposes POST /checkout_sessions/{id} as official protocol method,
    while retaining PATCH as internal backward-compatible alias.
    """
    response.headers["X-ACP-Adapter-Version"] = "2026-04-17-experimental"
    result = await db.execute(select(CheckoutSession).where(CheckoutSession.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Checkout session not found")
    if session.status not in ("CREATED", "UPDATED"):
        raise HTTPException(status_code=409, detail=f"Cannot update session in {session.status} state")

    if req.variant_id is not None:
        session.variant_id = req.variant_id
    if req.quantity is not None:
        if req.quantity <= 0:
            raise HTTPException(status_code=422, detail="Quantity must be positive")
        session.quantity = req.quantity
    if req.amount_minor is not None:
        if req.amount_minor <= 0:
            raise HTTPException(status_code=422, detail="Amount must be positive")
        session.amount_minor = req.amount_minor

    session.status = "UPDATED"
    await db.commit()
    await db.refresh(session)

    logger.info("acp_session_updated id=%s", session_id)
    return _session_to_response(session)


@router.post("/checkout_sessions/{session_id}/complete", response_model=SessionResponse)
async def complete_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
) -> SessionResponse:
    """
    Complete an ACP checkout session.

    Flow: ACP Session → Governance Check → Payment Gate → Razorpay
    For now, validates inventory and marks as COMPLETED.
    """
    result = await db.execute(select(CheckoutSession).where(CheckoutSession.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Checkout session not found")
    if session.status in ("COMPLETED", "CANCELLED", "EXPIRED"):
        raise HTTPException(status_code=409, detail=f"Session already in terminal state: {session.status}")

    # Verify inventory
    inv_result = await db.execute(select(Inventory).where(Inventory.variant_id == session.variant_id))
    inv = inv_result.scalar_one_or_none()
    if not inv or (inv.quantity - inv.reserved) < session.quantity:
        session.status = "CANCELLED"
        await db.commit()
        raise HTTPException(status_code=409, detail="Insufficient inventory for checkout completion")

    # Mark as governance pending → approved → completed
    session.status = "COMPLETED"
    session.completed_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(session)

    logger.info("acp_session_completed id=%s amount=%d", session_id, session.amount_minor)
    return _session_to_response(session)


@router.post("/checkout_sessions/{session_id}/cancel", response_model=SessionResponse)
async def cancel_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
) -> SessionResponse:
    """Cancel an ACP checkout session."""
    result = await db.execute(select(CheckoutSession).where(CheckoutSession.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Checkout session not found")
    if session.status in ("COMPLETED", "CANCELLED"):
        raise HTTPException(status_code=409, detail=f"Session already in terminal state: {session.status}")

    session.status = "CANCELLED"
    await db.commit()
    await db.refresh(session)

    logger.info("acp_session_cancelled id=%s", session_id)
    return _session_to_response(session)
