"""
Journey & Authorization API Router
POST /api/v1/journeys                    — Start new journey
GET  /api/v1/journeys/{id}               — Journey detail + decisions
GET  /api/v1/journeys                    — List journeys
POST /api/v1/journeys/{id}/run           — Execute buyer agent
GET  /api/v1/journeys/{id}/decisions     — All decisions with evidence
GET  /api/v1/journeys/{id}/audit         — Hash-chained audit trail
POST /api/v1/authorizations              — Create buyer authorization
GET  /api/v1/authorizations/{id}         — Authorization detail
"""

import logging
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import AuditService
from app.buyer.agent import BuyerAgent
from app.buyer.state import BuyerConstraints, BuyerIntent
from app.dependencies import get_db
from app.models import Authorization, Decision, Journey, Merchant

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["Journeys"])


class StartJourneyRequest(BaseModel):
    merchant_id: str
    authorization_id: str
    intent: dict
    buyer_type: str = "individual"


class CreateAuthorizationRequest(BaseModel):
    merchant_id: str
    max_amount_minor: int
    currency: str = "INR"
    purpose: str = "purchase"
    expires_in_minutes: int = 60
    buyer_session_id: Optional[str] = None


@router.post("/journeys", status_code=201)
async def create_journey(body: StartJourneyRequest, db: AsyncSession = Depends(get_db)):
    """Create a new buyer journey. Returns journey_id for subsequent operations."""
    merchant_id = body.merchant_id
    if merchant_id in ("default", "m-test-1"):
        m = (await db.execute(select(Merchant).limit(1))).scalar_one_or_none()
        if m:
            merchant_id = m.id
    else:
        m = await db.get(Merchant, merchant_id)
        if not m:
            m_first = (await db.execute(select(Merchant).limit(1))).scalar_one_or_none()
            if m_first:
                merchant_id = m_first.id

    journey = Journey(
        id=str(uuid.uuid4()),
        merchant_id=merchant_id,
        authorization_id=body.authorization_id,
        buyer_type=body.buyer_type,
        intent_json=body.intent,
        status="INTENT",
    )
    db.add(journey)

    audit = AuditService(db)
    await audit.record(
        "JOURNEY_STARTED", "api",
        {"merchant_id": body.merchant_id, "intent": body.intent},
        journey_id=journey.id,
    )

    await db.commit()
    return {
        "journey_id": journey.id,
        "status": journey.status,
        "created_at": journey.started_at.isoformat(),
    }


@router.get("/journeys/{journey_id}")
async def get_journey(journey_id: str, db: AsyncSession = Depends(get_db)):
    j = await db.get(Journey, journey_id)
    if not j:
        raise HTTPException(404, "Journey not found")
    return {
        "journey_id": j.id,
        "merchant_id": j.merchant_id,
        "status": j.status,
        "result": j.result,
        "failure_code": j.failure_code,
        "ai_provider": j.ai_provider,
        "started_at": j.started_at.isoformat() if j.started_at else None,
        "completed_at": j.completed_at.isoformat() if j.completed_at else None,
        "latency_ms": j.latency_ms,
        "intent": j.intent_json,
    }


@router.get("/journeys")
async def list_journeys(
    merchant_id: str,
    status: Optional[str] = None,
    result: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy.orm import selectinload
    mid = merchant_id
    m = await db.get(Merchant, merchant_id)
    if not m:
        slug_res = await db.execute(select(Merchant).where(Merchant.slug == merchant_id))
        m = slug_res.scalar_one_or_none()
    if not m:
        first_res = await db.execute(select(Merchant).limit(1))
        m = first_res.scalar_one_or_none()
    if m:
        mid = m.id

    stmt = select(Journey).options(selectinload(Journey.orders)).where(Journey.merchant_id == mid)
    if status:
        stmt = stmt.where(Journey.status == status)
    if result:
        stmt = stmt.where(Journey.result == result)
    stmt = stmt.order_by(Journey.started_at.desc()).limit(limit).offset(offset)
    result_rows = await db.execute(stmt)
    journeys = result_rows.scalars().all()
    return {
        "journeys": [
            {
                "journey_id": j.id,
                "status": j.status,
                "result": j.result,
                "failure_code": j.failure_code,
                "latency_ms": j.latency_ms,
                "rescue_attempts": j.rescue_attempts,
                "started_at": j.started_at.isoformat() if j.started_at else None,
                "intent": j.intent_json,
                "order_amount_minor": j.orders[0].total_amount_minor if j.orders else None,
                "razorpay_order_id": j.orders[0].razorpay_order_id if j.orders else None,
            }
            for j in journeys
        ]
    }


@router.post("/journeys/{journey_id}/run")
async def run_journey(journey_id: str, db: AsyncSession = Depends(get_db)):
    """Execute the buyer agent for a journey."""
    j = await db.get(Journey, journey_id)
    if not j:
        raise HTTPException(404, "Journey not found")
    if j.status not in ("INTENT", "REEVALUATING"):
        raise HTTPException(400, f"Journey cannot be run from status={j.status}")

    intent_data = j.intent_json or {}
    constraints_data = intent_data.get("constraints", {})
    constraints = BuyerConstraints(**constraints_data)
    intent = BuyerIntent(goal=intent_data.get("goal", "buy_product"), constraints=constraints)

    agent = BuyerAgent(db, j.merchant_id, journey_id, j.authorization_id)
    proposal = await agent.run(intent)

    # Refresh journey
    await db.refresh(j)

    if proposal:
        return {
            "journey_id": journey_id,
            "status": j.status,
            "proposal": proposal.model_dump(),
        }
    else:
        return {
            "journey_id": journey_id,
            "status": j.status,
            "failure_code": j.failure_code,
            "proposal": None,
        }


@router.get("/journeys/{journey_id}/decisions")
async def get_decisions(journey_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Decision)
        .where(Decision.journey_id == journey_id)
        .order_by(Decision.step.asc())
    )
    decisions = result.scalars().all()
    return {
        "journey_id": journey_id,
        "decisions": [
            {
                "step": d.step,
                "type": d.type,
                "result": d.result,
                "evidence": d.evidence_json,
                "tool_calls": d.tool_calls_json,
                "latency_ms": d.latency_ms,
            }
            for d in decisions
        ],
    }


@router.get("/journeys/{journey_id}/audit")
async def get_journey_audit(journey_id: str, db: AsyncSession = Depends(get_db)):
    audit = AuditService(db)
    events = await audit.get_events_for_journey(journey_id)
    return {
        "journey_id": journey_id,
        "events": [
            {
                "id": e.id,
                "sequence": e.sequence,
                "event_type": e.event_type,
                "actor": e.actor,
                "payload": e.payload_json,
                "event_hash": e.event_hash,
                "previous_hash": e.previous_hash,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in events
        ],
    }


@router.post("/authorizations", status_code=201)
async def create_authorization(body: CreateAuthorizationRequest, db: AsyncSession = Depends(get_db)):
    merchant_id = body.merchant_id
    if merchant_id in ("default", "m-test-1"):
        m = (await db.execute(select(Merchant).limit(1))).scalar_one_or_none()
        if m:
            merchant_id = m.id
    else:
        m = await db.get(Merchant, merchant_id)
        if not m:
            m_first = (await db.execute(select(Merchant).limit(1))).scalar_one_or_none()
            if m_first:
                merchant_id = m_first.id

    auth = Authorization(
        id=str(uuid.uuid4()),
        buyer_session_id=body.buyer_session_id,
        merchant_id=merchant_id,
        max_amount_minor=body.max_amount_minor,
        currency=body.currency,
        purpose=body.purpose,
        status="active",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=body.expires_in_minutes),
    )
    db.add(auth)
    await db.commit()
    return {
        "authorization_id": auth.id,
        "max_amount_minor": auth.max_amount_minor,
        "currency": auth.currency,
        "status": auth.status,
        "expires_at": auth.expires_at.isoformat(),
    }


@router.get("/authorizations/{auth_id}")
async def get_authorization(auth_id: str, db: AsyncSession = Depends(get_db)):
    auth = await db.get(Authorization, auth_id)
    if not auth:
        raise HTTPException(404, "Authorization not found")
    now = datetime.now(timezone.utc)
    expiry = auth.expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    is_expired = now >= expiry
    return {
        "authorization_id": auth.id,
        "status": auth.status,
        "max_amount_minor": auth.max_amount_minor,
        "amount_used_minor": auth.amount_used_minor,
        "currency": auth.currency,
        "expires_at": auth.expires_at.isoformat(),
        "is_expired": is_expired,
    }
