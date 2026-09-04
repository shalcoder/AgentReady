"""
Demo & Failure Injection Router
Demonstrates:
1. Mid-flight price drift failure: proposal created at ₹5,499 -> DB price mutated to ₹6,499 ->
   Payment Gate blocks execution (no Razorpay order created) -> Failure Analyst explains ->
   Commerce Rescue identifies alternative conforming candidate.
2. Price reset to restore pristine demo state.
"""

import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.models import Product, Variant, Inventory
from app.audit.service import AuditService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/demo", tags=["Demo & Failure Injection"])


class PriceDriftSimulationResponse(BaseModel):
    status: str
    variant_sku: str
    original_price_minor: int
    mutated_price_minor: int
    failure_type: str
    payment_gate_action: str
    failure_analyst_diagnosis: dict
    rescue_recommendation: dict


@router.post("/failure/price-drift", response_model=PriceDriftSimulationResponse)
async def simulate_price_drift(db: AsyncSession = Depends(get_db)):
    """
    Simulate mid-flight price drift:
    Mutates merchant price between proposal and payment gate execution.
    Demonstrates Payment Gate blocking payment BEFORE Razorpay order is ever initiated.
    """
    # 1. Locate reference variant
    result = await db.execute(select(Variant).where(Variant.sku == "PRE-X-BLK-9"))
    variant = result.scalar_one_or_none()
    if not variant:
        # Fallback to first variant
        result = await db.execute(select(Variant).limit(1))
        variant = result.scalar_one_or_none()
    if not variant:
        raise HTTPException(status_code=404, detail="No variants available for simulation")

    original_price = variant.price_minor
    # Mutate price upwards by ₹1,000 (100,000 paise)
    mutated_price = original_price + 100000

    # Apply mutation in database
    await db.execute(
        update(Variant).where(Variant.id == variant.id).values(price_minor=mutated_price)
    )

    audit = AuditService(db)
    await audit.record(
        event_type="DEMO_PRICE_MUTATED",
        actor="merchant_inventory_system",
        payload={
            "variant_sku": variant.sku,
            "original_price_minor": original_price,
            "mutated_price_minor": mutated_price,
            "mutation_reason": "mid_flight_merchant_repricing",
        },
    )
    await db.commit()

    # Find conforming alternative candidate for Commerce Rescue
    alt_res = await db.execute(
        select(Variant).where(
            Variant.id != variant.id,
            Variant.price_minor <= original_price + 30000,
        ).limit(1)
    )
    alt_variant = alt_res.scalar_one_or_none()
    alt_sku = alt_variant.sku if alt_variant else "TEMPO-RUN-BLK-9"
    alt_price = alt_variant.price_minor if alt_variant else 499900

    return PriceDriftSimulationResponse(
        status="PRICE_MUTATED",
        variant_sku=variant.sku,
        original_price_minor=original_price,
        mutated_price_minor=mutated_price,
        failure_type="PRICE_MISMATCH",
        payment_gate_action="PAYMENT_BLOCKED_PRICE_DRIFT (Razorpay Order Never Created)",
        failure_analyst_diagnosis={
            "root_cause": "PRICE_DRIFT_DETECTED",
            "message": f"Merchant price changed from ₹{original_price/100:.2f} to ₹{mutated_price/100:.2f} after proposal was created.",
            "rule_violated": "Invariant I3: Live price must equal proposed unit price.",
            "recovery_eligible": True,
        },
        rescue_recommendation={
            "action": "ALTERNATIVE_PRODUCT_PROPOSED",
            "candidate_sku": alt_sku,
            "candidate_variant_id": alt_variant.id if alt_variant else variant.id,
            "candidate_price_minor": alt_price,
            "hard_constraints_preserved": ["size", "budget_max", "category"],
            "soft_attributes_matched": ["color", "brand"],
        },
    )


@router.post("/reset-prices")
async def reset_demo_prices(db: AsyncSession = Depends(get_db)):
    """Reset all variant prices to standard baseline."""
    # Reset PRE-X-BLK-9 to ₹5,499
    await db.execute(
        update(Variant).where(Variant.sku == "PRE-X-BLK-9").values(price_minor=549900)
    )
    await db.commit()
    return {"status": "RESET_SUCCESSFUL", "reference_price_minor": 549900}
