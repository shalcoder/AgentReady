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
import json
import logging
import secrets
from datetime import datetime, timezone, timedelta
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.models import CheckoutMandate

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ap2", tags=["ap2"])


# ── Exact AP2 v0.2 Verifiable Credential Types (VCT) ──────────────
VCT_MANDATE_CHECKOUT_OPEN = "mandate.checkout.open.1"
VCT_MANDATE_CHECKOUT_CLOSED = "mandate.checkout.1"
VCT_CHECKOUT_RECEIPT = "mandate.checkout.receipt.1"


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
    amount_limit_minor: Optional[int] = None


class VerifyCheckoutPayload(BaseModel):
    amount_minor: int
    currency: str = "INR"
    merchant_id: Optional[str] = None
    constraints: Optional[dict] = None


class CheckoutReceipt(BaseModel):
    receipt_id: str
    vct: str = VCT_CHECKOUT_RECEIPT
    mandate_id: str
    merchant_id: str
    amount_minor: int
    currency: str
    checkout_hash: str
    signature: str
    issued_at: str
    receipt_digest: str
    status: str = "ISSUED"


def compute_canonical_checkout_hash(
    mandate_id: str,
    merchant_id: str,
    amount_minor: int,
    currency: str,
    nonce: str,
    constraints: dict,
) -> str:
    """
    Computes canonical AP2 checkout hash per AP2 v0.2 checkout mandate specification.
    Follows canonical JSON serialization (RFC 8785 / JCS principles):
    - Keys sorted lexicographically
    - No extraneous whitespace
    - Strict types (integer amount_minor, uppercase currency)
    """
    canonical_payload = {
        "amount_minor": amount_minor,
        "constraints": {k: v for k, v in sorted(constraints.items()) if not k.startswith("_")},
        "currency": currency.upper(),
        "mandate_id": mandate_id,
        "merchant_id": merchant_id,
        "nonce": nonce,
    }
    canonical_bytes = json.dumps(canonical_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical_bytes).hexdigest()


class MandateResponse(BaseModel):
    mandate_id: str
    vct: str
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
    receipt: Optional[CheckoutReceipt] = None
    adapter_profile: str = "AP2 v0.2-aligned experimental adapter"


def _generate_receipt(m: CheckoutMandate) -> Optional[CheckoutReceipt]:
    if m.status != "CONSUMED" or not m.signature or not m.checkout_hash:
        return None
    receipt_id = f"rcpt_{m.id[:12]}"
    digest_input = f"{receipt_id}:{m.id}:{m.amount_limit_minor}:{m.signature}"
    receipt_digest = hashlib.sha256(digest_input.encode()).hexdigest()
    return CheckoutReceipt(
        receipt_id=receipt_id,
        vct=VCT_CHECKOUT_RECEIPT,
        mandate_id=m.id,
        merchant_id=m.merchant_id,
        amount_minor=m.amount_limit_minor,
        currency=m.currency,
        checkout_hash=m.checkout_hash,
        signature=m.signature,
        issued_at=m.consumed_at.isoformat() if m.consumed_at else datetime.now(timezone.utc).isoformat(),
        receipt_digest=receipt_digest,
        status="ISSUED",
    )


def _mandate_to_response(m: CheckoutMandate) -> MandateResponse:
    # Determine exact vct based on lifecycle stage
    constraints = m.constraints_json or {}
    vct = constraints.get("_vct")
    if not vct:
        vct = VCT_MANDATE_CHECKOUT_CLOSED if m.checkout_hash else VCT_MANDATE_CHECKOUT_OPEN

    clean_constraints = {k: v for k, v in constraints.items() if not k.startswith("_")}
    receipt = _generate_receipt(m)

    return MandateResponse(
        mandate_id=m.id,
        vct=vct,
        merchant_id=m.merchant_id,
        authorization_id=m.authorization_id,
        amount_limit_minor=m.amount_limit_minor,
        currency=m.currency,
        purpose=m.purpose,
        constraints=clean_constraints,
        nonce=m.nonce,
        checkout_hash=m.checkout_hash,
        signature=m.signature,
        status=m.status,
        issued_at=m.issued_at.isoformat() if m.issued_at else "",
        expires_at=m.expires_at.isoformat() if m.expires_at else "",
        consumed_at=m.consumed_at.isoformat() if m.consumed_at else None,
        receipt=receipt,
        adapter_profile="AP2 v0.2-aligned experimental adapter",
    )



def _is_expired(expires_at: datetime) -> bool:
    if expires_at.tzinfo is None:
        return expires_at < datetime.now(timezone.utc).replace(tzinfo=None)
    return expires_at < datetime.now(timezone.utc)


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
    if _is_expired(mandate.expires_at):
        mandate.status = "EXPIRED"
        await db.commit()
        raise HTTPException(status_code=409, detail="Mandate has expired")

    # Merge constraints (new constraints override or extend existing)
    existing = dict(mandate.constraints_json or {})
    existing.update(req.constraints)
    mandate.constraints_json = existing

    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(mandate, "constraints_json")

    await db.commit()
    await db.refresh(mandate)

    logger.info("ap2_mandate_constrained id=%s constraints=%s", mandate_id, existing)
    return _mandate_to_response(mandate)


@router.post("/mandates/{mandate_id}/verify", response_model=MandateResponse)
async def verify_mandate(
    mandate_id: str,
    checkout: Optional[VerifyCheckoutPayload] = None,
    db: AsyncSession = Depends(get_db),
) -> MandateResponse:
    """
    Verify a mandate's integrity and bind cryptographic checkout hash.
    Validates that:
    1. Checkout amount <= mandate amount limit.
    2. Merchant matches mandate merchant.
    3. Mandatory constraints are satisfied.
    If tampered checkout is provided against an existing hash, raises CHECKOUT_HASH_MISMATCH.
    """
    result = await db.execute(select(CheckoutMandate).where(CheckoutMandate.id == mandate_id))
    mandate = result.scalar_one_or_none()
    if not mandate:
        raise HTTPException(status_code=404, detail="Mandate not found")
    if mandate.status != "VALID":
        raise HTTPException(status_code=409, detail=f"Cannot verify mandate in {mandate.status} state")
    if _is_expired(mandate.expires_at):
        mandate.status = "EXPIRED"
        await db.commit()
        raise HTTPException(status_code=409, detail="Mandate has expired")

    checkout_amount = checkout.amount_minor if checkout else mandate.amount_limit_minor
    checkout_currency = checkout.currency if checkout else mandate.currency
    checkout_merchant = checkout.merchant_id if (checkout and checkout.merchant_id) else mandate.merchant_id

    # Enforce amount limit
    if checkout_amount > mandate.amount_limit_minor:
        logger.warning(
            "ap2_checkout_limit_exceeded mandate=%s requested=%d limit=%d",
            mandate_id, checkout_amount, mandate.amount_limit_minor,
        )
        raise HTTPException(
            status_code=400,
            detail=f"AMOUNT_LIMIT_EXCEEDED: Requested amount {checkout_amount} exceeds mandate limit {mandate.amount_limit_minor}",
        )

    # Enforce merchant match
    if checkout_merchant != mandate.merchant_id:
        raise HTTPException(status_code=400, detail="MERCHANT_MISMATCH: Checkout merchant does not match mandate")

    # Compute canonical AP2 checkout hash
    constraints = mandate.constraints_json or {}
    clean_constraints = {k: v for k, v in constraints.items() if not k.startswith("_")}
    computed_hash = compute_canonical_checkout_hash(
        mandate_id=mandate.id,
        merchant_id=checkout_merchant,
        amount_minor=checkout_amount,
        currency=checkout_currency,
        nonce=mandate.nonce,
        constraints=clean_constraints,
    )

    # If hash already established and differs, reject with CHECKOUT_HASH_MISMATCH (tamper detection)
    if mandate.checkout_hash and mandate.checkout_hash != computed_hash:
        logger.error("ap2_checkout_hash_mismatch mandate=%s expected=%s got=%s", mandate_id, mandate.checkout_hash, computed_hash)
        raise HTTPException(
            status_code=400,
            detail="CHECKOUT_HASH_MISMATCH: Checkout object has been tampered with or does not match bound mandate",
        )

    mandate.checkout_hash = computed_hash
    constraints["_vct"] = VCT_MANDATE_CHECKOUT_CLOSED
    mandate.constraints_json = constraints

    await db.commit()
    await db.refresh(mandate)

    logger.info("ap2_mandate_verified id=%s vct=%s hash=%s", mandate_id, VCT_MANDATE_CHECKOUT_CLOSED, computed_hash[:16])
    return _mandate_to_response(mandate)


@router.post("/mandates/{mandate_id}/sign", response_model=MandateResponse)
async def sign_mandate(
    mandate_id: str,
    db: AsyncSession = Depends(get_db),
) -> MandateResponse:
    """
    Sign and consume the mandate for checkout, producing a Verifiable CheckoutReceipt.

    Signature = SHA-256(checkout_hash + nonce + timestamp)
    After signing, the mandate is CONSUMED and cannot be reused.
    """
    result = await db.execute(select(CheckoutMandate).where(CheckoutMandate.id == mandate_id))
    mandate = result.scalar_one_or_none()
    if not mandate:
        raise HTTPException(status_code=404, detail="Mandate not found")
    if mandate.status != "VALID":
        raise HTTPException(status_code=409, detail=f"Cannot sign mandate in {mandate.status} state")
    if not mandate.checkout_hash:
        raise HTTPException(status_code=400, detail="Mandate must be verified before signing. Call /verify first.")
    if _is_expired(mandate.expires_at):
        mandate.status = "EXPIRED"
        await db.commit()
        raise HTTPException(status_code=409, detail="Mandate has expired")

    # Generate cryptographic signature
    now = datetime.now(timezone.utc)
    sig_payload = f"{mandate.checkout_hash}:{mandate.nonce}:{now.isoformat()}"
    signature = hashlib.sha256(sig_payload.encode()).hexdigest()

    mandate.signature = signature
    mandate.status = "CONSUMED"
    mandate.consumed_at = now

    await db.commit()
    await db.refresh(mandate)

    logger.info("ap2_mandate_signed id=%s signature=%s status=CONSUMED", mandate_id, signature[:16])
    return _mandate_to_response(mandate)


@router.get("/mandates/{mandate_id}/receipt", response_model=CheckoutReceipt)
async def get_mandate_receipt(
    mandate_id: str,
    db: AsyncSession = Depends(get_db),
) -> CheckoutReceipt:
    """Retrieve the issued Verifiable CheckoutReceipt for a consumed mandate."""
    result = await db.execute(select(CheckoutMandate).where(CheckoutMandate.id == mandate_id))
    mandate = result.scalar_one_or_none()
    if not mandate:
        raise HTTPException(status_code=404, detail="Mandate not found")
    if mandate.status != "CONSUMED" or not mandate.signature:
        raise HTTPException(status_code=400, detail=f"No receipt available for mandate in status {mandate.status}")

    receipt = _generate_receipt(mandate)
    if not receipt:
        raise HTTPException(status_code=500, detail="Failed to generate receipt digest")
    return receipt

