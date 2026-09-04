"""
Commerce Rescue Router (CTO #5, #6, #7, #8)

Bounded rescue system that attempts to recover failed AI buyer journeys
within merchant policy constraints.

INVARIANT: Budget and size are NEVER relaxed. MAX_RESCUE_ATTEMPTS=2.
INVARIANT: RECOVERED requires full pipeline: rescue → proposal → governance → transaction.
"""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.models import (
    Journey, Variant, Inventory, Product, Policy, Merchant, Failure,
)
from app.rescue.relaxation import (
    MAX_RESCUE_ATTEMPTS,
    MAX_CANDIDATES,
    ALLOWED_RESCUE_ACTIONS,
    FORBIDDEN_RESCUE_ACTIONS,
    CONSTRAINT_POLICY,
    get_hard_constraints,
    get_relaxable_constraints,
    evaluate_stage1_hard_filter,
    compute_rescue_score,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/rescue", tags=["rescue"])


# ── Request / Response schemas ────────────────────────────────────

class RescueAttemptRequest(BaseModel):
    journey_id: str
    failure_code: str
    original_constraints: dict = Field(default_factory=dict)


class RescueCandidate(BaseModel):
    variant_id: str
    sku: str
    product_name: str
    amount_minor: int
    currency: str = "INR"
    attributes: dict = Field(default_factory=dict)
    rescue_score: float = 0.0
    hard_constraints_satisfied: bool = True
    soft_constraints_matched: list[str] = Field(default_factory=list)
    soft_constraints_relaxed: list[str] = Field(default_factory=list)


class RescueAttemptResponse(BaseModel):
    rescue_status: str  # RECOVERED, RESCUE_EXHAUSTED, SAFE_BLOCK, NOT_RECOVERABLE
    rescue_action: str  # SEARCH_ALTERNATIVE, SUBSTITUTE, ESCALATE, STOP
    original_failure: str
    candidate: RescueCandidate | None = None
    all_candidates_count: int = 0
    rescue_score: float = 0.0
    rescue_attempts_used: int = 0
    max_rescue_attempts: int = MAX_RESCUE_ATTEMPTS
    reason: str = ""


# ── Endpoints ─────────────────────────────────────────────────────

@router.post("/attempt", response_model=RescueAttemptResponse)
async def attempt_rescue(
    req: RescueAttemptRequest,
    db: AsyncSession = Depends(get_db),
) -> RescueAttemptResponse:
    """
    Attempt to rescue a failed AI buyer journey.

    Flow:
    1. Check journey exists and is in FAILED state
    2. Check rescue_attempts < MAX_RESCUE_ATTEMPTS
    3. Load merchant policy → check allow_substitution and allowed_recovery_actions
    4. Extract hard constraints (immutable) and soft constraints (relaxable)
    5. Search catalog with hard constraints, relaxed soft constraints
    6. Rank candidates with rescue_score objective function
    7. If best candidate found → return SEARCH_ALTERNATIVE
    8. If no candidate → RESCUE_EXHAUSTED or SAFE_BLOCK
    """

    # 1. Load journey
    result = await db.execute(select(Journey).where(Journey.id == req.journey_id))
    journey = result.scalar_one_or_none()

    if not journey:
        raise HTTPException(status_code=404, detail="Journey not found")

    # 2. Check rescue budget (CTO #7)
    if journey.rescue_attempts >= MAX_RESCUE_ATTEMPTS:
        return RescueAttemptResponse(
            rescue_status="RESCUE_EXHAUSTED",
            rescue_action="STOP",
            original_failure=req.failure_code,
            rescue_attempts_used=journey.rescue_attempts,
            reason=f"Max rescue attempts ({MAX_RESCUE_ATTEMPTS}) exhausted. Safe stop.",
        )

    # 3. Check merchant policy
    policy_result = await db.execute(
        select(Policy)
        .where(Policy.merchant_id == journey.merchant_id, Policy.is_active == True)
        .order_by(Policy.version.desc())
        .limit(1)
    )
    policy = policy_result.scalar_one_or_none()

    if not policy or not policy.allow_substitution:
        journey.rescue_attempts += 1
        await db.commit()
        return RescueAttemptResponse(
            rescue_status="NOT_RECOVERABLE",
            rescue_action="STOP",
            original_failure=req.failure_code,
            rescue_attempts_used=journey.rescue_attempts,
            reason="Merchant policy does not allow substitution. Safe stop.",
        )

    # Check if SEARCH_ALTERNATIVE is in allowed_recovery_actions
    allowed_actions = policy.allowed_recovery_actions or ALLOWED_RESCUE_ACTIONS
    if "SEARCH_ALTERNATIVE" not in allowed_actions:
        journey.rescue_attempts += 1
        await db.commit()
        return RescueAttemptResponse(
            rescue_status="NOT_RECOVERABLE",
            rescue_action="ESCALATE",
            original_failure=req.failure_code,
            rescue_attempts_used=journey.rescue_attempts,
            reason="SEARCH_ALTERNATIVE not in merchant allowed_recovery_actions.",
        )

    # 4. Extract hard and soft constraints
    constraints = req.original_constraints
    hard = get_hard_constraints(constraints)
    soft = get_relaxable_constraints(constraints)

    # 5. Search catalog with hard constraints
    query = (
        select(Variant, Product, Inventory)
        .join(Product, Variant.product_id == Product.id)
        .outerjoin(Inventory, Inventory.variant_id == Variant.id)
        .where(
            Product.merchant_id == journey.merchant_id,
            Variant.status == "active",
            Product.status == "active",
        )
    )

    # Apply hard constraint filters
    if "category" in hard:
        query = query.where(Product.category == hard["category"])
    if "budget_max" in hard:
        query = query.where(Variant.price_minor <= hard["budget_max"])
    if "budget_min" in hard:
        query = query.where(Variant.price_minor >= hard["budget_min"])

    search_result = await db.execute(query)
    rows = search_result.all()

    # Stage 1 — Hard Filter: Remove any candidate failing any immutable constraint
    candidates: list[RescueCandidate] = []
    original_price = hard.get("budget_max", 0)

    for variant, product, inv in rows:
        attrs = variant.attributes_json or {}
        available = (inv.quantity - inv.reserved) if inv else 0

        # Run Stage 1 Hard Filter (budget, size, category, quantity, gender, etc.)
        hard_ok, reason = evaluate_stage1_hard_filter(
            candidate_attrs=attrs,
            category=product.category,
            price_minor=variant.price_minor,
            available_stock=available,
            hard_constraints=hard,
        )

        if not hard_ok:
            logger.debug(
                "rescue_candidate_stage1_rejected sku=%s reason=%s",
                variant.sku, reason,
            )
            continue

        # Check price delta within policy tolerance
        if original_price > 0:
            price_delta_pct = abs(variant.price_minor - original_price) / original_price * 100
            max_delta = policy.max_substitution_price_delta_pct
            if price_delta_pct > max_delta and variant.price_minor > original_price:
                logger.debug(
                    "rescue_candidate_price_delta_exceeded sku=%s delta=%.1f%% max=%.1f%%",
                    variant.sku, price_delta_pct, max_delta,
                )
                continue

        # Stage 2 — Soft Ranking: Only candidates that passed Stage 1 are scored
        matched = []
        relaxed = []
        for key, info in soft.items():
            orig_val = info["value"]
            cand_val = attrs.get(key)
            if cand_val == orig_val:
                matched.append(key)
            elif cand_val is not None:
                relaxed.append(key)

        rescue_score = compute_rescue_score(
            candidate_attrs=attrs,
            original_constraints=constraints,
            candidate_price_minor=variant.price_minor,
            original_price_minor=original_price,
        )

        candidates.append(RescueCandidate(
            variant_id=variant.id,
            sku=variant.sku,
            product_name=product.name,
            amount_minor=variant.price_minor,
            currency=variant.currency,
            attributes=attrs,
            rescue_score=rescue_score,
            hard_constraints_satisfied=True,
            soft_constraints_matched=matched,
            soft_constraints_relaxed=relaxed,
        ))

    # 7. Rank and select best candidate
    candidates.sort(key=lambda c: c.rescue_score, reverse=True)
    top_candidates = candidates[:MAX_CANDIDATES]

    journey.rescue_attempts += 1

    if top_candidates:
        best = top_candidates[0]
        # Don't automatically mark as RECOVERED — CTO #8 requires full pipeline
        # Only mark journey as having a rescue candidate available
        await db.commit()

        logger.info(
            "rescue_candidate_found journey_id=%s sku=%s score=%.3f attempts=%d",
            req.journey_id, best.sku, best.rescue_score, journey.rescue_attempts,
        )

        return RescueAttemptResponse(
            rescue_status="CANDIDATE_FOUND",
            rescue_action="SEARCH_ALTERNATIVE",
            original_failure=req.failure_code,
            candidate=best,
            all_candidates_count=len(candidates),
            rescue_score=best.rescue_score,
            rescue_attempts_used=journey.rescue_attempts,
            reason=f"Found {len(candidates)} alternatives. Best: {best.sku} (score: {best.rescue_score}). "
                   f"Matched: {best.soft_constraints_matched}. Relaxed: {best.soft_constraints_relaxed}.",
        )
    else:
        await db.commit()

        logger.info(
            "rescue_exhausted journey_id=%s attempts=%d",
            req.journey_id, journey.rescue_attempts,
        )

        return RescueAttemptResponse(
            rescue_status="RESCUE_EXHAUSTED",
            rescue_action="STOP",
            original_failure=req.failure_code,
            all_candidates_count=0,
            rescue_attempts_used=journey.rescue_attempts,
            reason="No alternative candidates satisfy hard constraints within policy bounds. Safe stop.",
        )


@router.get("/policy")
async def get_rescue_policy():
    """Return the constraint relaxation policy and rescue bounds."""
    return {
        "constraint_policy": CONSTRAINT_POLICY,
        "max_rescue_attempts": MAX_RESCUE_ATTEMPTS,
        "max_candidates": MAX_CANDIDATES,
        "allowed_actions": ALLOWED_RESCUE_ACTIONS,
        "forbidden_actions": FORBIDDEN_RESCUE_ACTIONS,
    }


@router.get("/actions")
async def get_rescue_actions():
    """Return allowed and forbidden rescue actions."""
    return {
        "allowed": [
            {"action": "SEARCH_ALTERNATIVE", "description": "Search catalog for alternative products matching relaxed soft constraints"},
            {"action": "REFRESH_INVENTORY", "description": "Re-check inventory for the originally selected variant"},
            {"action": "REFRESH_PRICE", "description": "Re-check price for the originally selected variant"},
            {"action": "SUBSTITUTE", "description": "Replace failed variant with best rescue candidate"},
            {"action": "REQUEST_CONFIRMATION", "description": "Ask buyer to confirm substitution before proceeding"},
            {"action": "ESCALATE", "description": "Escalate to human agent for manual resolution"},
            {"action": "STOP", "description": "Safely terminate journey — no recovery possible"},
        ],
        "forbidden": [
            {"action": "CHANGE_PRICE", "description": "Modify product price to satisfy buyer budget"},
            {"action": "OVERRIDE_POLICY", "description": "Bypass merchant policy limits"},
            {"action": "CREATE_UNAUTHORIZED_DISCOUNT", "description": "Create discount without merchant approval"},
            {"action": "OVERRIDE_SPENDING_LIMIT", "description": "Exceed buyer authorization spending cap"},
            {"action": "BYPASS_GOVERNANCE", "description": "Skip Transaction Safety Checks"},
        ],
    }
