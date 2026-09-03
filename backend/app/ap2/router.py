"""
AP2 (Authorization Protocol 2) Mandate Router (CTO #19)

AP2-inspired mandate model:
  open mandate → constrained checkout → cryptographic binding → verification

Endpoints:
  POST   /ap2/mandates                → mandate.open
  PATCH  /ap2/mandates/{id}/constrain → mandate.constrain
  POST   /ap2/mandates/{id}/verify    → mandate.verify
  POST   /ap2/mandates/{id}/sign      → checkout.sign
"""

import hashlib
import logging
import secrets
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.models import CheckoutMandate

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ap2", tags=["ap2"])


# ── Schemas ───────────────────────────────────────────────────────

class OpenMandateRequest(BaseModel):
    merchant_id: str
    authorization_id: str
    amount_limit_minor: int
    currency: str = "INR"
    purpose: str = "purchase"
    constraints: dict = Field(default_factory=dict)
    expires_in_minutes: int = 30


class ConstrainMandateRequest(BaseModel):
    constraints: dict


class MandateResponse(BaseModel):
    mandate_id: str
    merchant_id: str
    authorization_id: str
    amount_limit_minor: int
    currency: str
    purpose: str
    constraints: dict
    nonce: str
    checkout_hash: str | None
    signature: str | None
    status: str
    issued_at: str
    expires_at: str
    consumed_at: str | None = None


def _mandate_to_response(m: CheckoutMandate) -> MandateResponse:
    return MandateResponse(
        mandate_id=m.id,
        merchant_id=m.merchant_id,
        authorization_id=m.authorization_id,
        amount_limit_minor=m.amount_limit_minor,
        currency=m.currency,
        purpose=m.purpose,
        constraints=m.constraints_json or {},
        nonce=m.nonce,
        checkout_hash=m.checkout_hash,
        signature=m.signature,
        status=m.status,
        issued_at=m.issued_at.isoformat() if m.issued_at else "",
        expires_at=m.expires_at.isoformat() if m.expires_at else "",
        consumed_at=m.consumed_at.isoformat() if m.consumed_at else None,
    )


# ── Endpoints ─────────────────────────────────────────────────────

@router.post("/mandates", response_model=MandateResponse)
async def open_mandate(
    req: OpenMandateRequest,
    db: AsyncSession = Depends(get_db),
) -> MandateResponse:
    """Open a new AP2 checkout mandate."""
    nonce = secrets.token_hex(32)

    mandate = CheckoutMandate(
        merchant_id=req.merchant_id,
        authorization_id=req.authorization_id,
        amount_limit_minor=req.amount_limit_minor,
        currency=req.currency,
        purpose=req.purpose,
        constraints_json=req.constraints,
        nonce=nonce,
        status="VALID",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=req.expires_in_minutes),
    )
    db.add(mandate)
    await db.commit()
    await db.refresh(mandate)

    logger.info("ap2_mandate_opened id=%s merchant=%s amount=%d", mandate.id, req.merchant_id, req.amount_limit_minor)
    return _mandate_to_response(mandate)


@router.patch("/mandates/{mandate_id}/constrain", response_model=MandateResponse)
async def constrain_mandate(
    mandate_id: str,
    req: ConstrainMandateRequest,
    db: AsyncSession = Depends(get_db),
) -> MandateResponse:
    """Add or tighten constraints on an existing mandate."""
    result = await db.execute(select(CheckoutMandate).where(CheckoutMandate.id == mandate_id))
    mandate = result.scalar_one_or_none()
    if not mandate:
        raise HTTPException(status_code=404, detail="Mandate not found")
    if mandate.status != "VALID":
        raise HTTPException(status_code=409, detail=f"Cannot constrain mandate in {mandate.status} state")
    if mandate.expires_at < datetime.now(timezone.utc):
        mandate.status = "EXPIRED"
        await db.commit()
        raise HTTPException(status_code=409, detail="Mandate has expired")

    # Merge constraints (new constraints override or extend existing)
    existing = mandate.constraints_json or {}
    existing.update(req.constraints)
    mandate.constraints_json = existing

    await db.commit()
    await db.refresh(mandate)

    logger.info("ap2_mandate_constrained id=%s constraints=%s", mandate_id, existing)
    return _mandate_to_response(mandate)


@router.post("/mandates/{mandate_id}/verify", response_model=MandateResponse)
async def verify_mandate(
    mandate_id: str,
    db: AsyncSession = Depends(get_db),
) -> MandateResponse:
    """
    Verify a mandate's integrity and generate checkout hash.

    Hash = SHA-256(mandate_id + merchant_id + amount + nonce + constraints)
    """
    result = await db.execute(select(CheckoutMandate).where(CheckoutMandate.id == mandate_id))
    mandate = result.scalar_one_or_none()
    if not mandate:
        raise HTTPException(status_code=404, detail="Mandate not found")
    if mandate.status != "VALID":
        raise HTTPException(status_code=409, detail=f"Cannot verify mandate in {mandate.status} state")
    if mandate.expires_at < datetime.now(timezone.utc):
        mandate.status = "EXPIRED"
        await db.commit()
        raise HTTPException(status_code=409, detail="Mandate has expired")

    # Compute checkout hash
    import json
    hash_payload = f"{mandate.id}:{mandate.merchant_id}:{mandate.amount_limit_minor}:{mandate.nonce}:{json.dumps(mandate.constraints_json, sort_keys=True)}"
    checkout_hash = hashlib.sha256(hash_payload.encode()).hexdigest()
    mandate.checkout_hash = checkout_hash

    await db.commit()
    await db.refresh(mandate)

    logger.info("ap2_mandate_verified id=%s hash=%s", mandate_id, checkout_hash[:16])
    return _mandate_to_response(mandate)


@router.post("/mandates/{mandate_id}/sign", response_model=MandateResponse)
async def sign_mandate(
    mandate_id: str,
    db: AsyncSession = Depends(get_db),
) -> MandateResponse:
    """
    Sign and consume the mandate for checkout.

    Signature = SHA-256(checkout_hash + nonce + timestamp)
    After signing, the mandate is consumed and cannot be reused.
    """
    result = await db.execute(select(CheckoutMandate).where(CheckoutMandate.id == mandate_id))
    mandate = result.scalar_one_or_none()
    if not mandate:
        raise HTTPException(status_code=404, detail="Mandate not found")
    if mandate.status != "VALID":
        raise HTTPException(status_code=409, detail=f"Cannot sign mandate in {mandate.status} state")
    if not mandate.checkout_hash:
        raise HTTPException(status_code=400, detail="Mandate must be verified before signing. Call /verify first.")
    if mandate.expires_at < datetime.now(timezone.utc):
        mandate.status = "EXPIRED"
        await db.commit()
        raise HTTPException(status_code=409, detail="Mandate has expired")

    # Generate signature
    now = datetime.now(timezone.utc)
    sig_payload = f"{mandate.checkout_hash}:{mandate.nonce}:{now.isoformat()}"
    signature = hashlib.sha256(sig_payload.encode()).hexdigest()

    mandate.signature = signature
    mandate.status = "CONSUMED"
    mandate.consumed_at = now

    await db.commit()
    await db.refresh(mandate)

    logger.info("ap2_mandate_signed id=%s signature=%s", mandate_id, signature[:16])
    return _mandate_to_response(mandate)
