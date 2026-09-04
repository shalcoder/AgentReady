"""
Webhook Handler — Razorpay webhook receiver with HMAC signature verification.
SECURITY: Raw body MUST be read before any parsing.
INVARIANT I5: Webhook idempotency via provider_event_id UNIQUE constraint.
"""

import hashlib
import hmac
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import AuditService
from app.config import settings
from app.dependencies import get_db
from app.models import Order, Payment, WebhookEvent
from sqlalchemy import update

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Webhooks"])


def verify_webhook_signature(body: bytes, signature: str, secret: str) -> bool:
    """
    Verify Razorpay webhook signature via HMAC-SHA256.
    Uses constant-time comparison (hmac.compare_digest) to prevent timing attacks.
    """
    expected = hmac.new(
        secret.encode("utf-8"), body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


class RazorpayWebhookPayload(BaseModel):
    event: str
    payload: dict = {}
    entity: str = "event"
    account_id: str = ""
    contains: list[str] = []


@router.post("/webhooks/razorpay")
async def handle_razorpay_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Razorpay webhook receiver.
    Steps per spec 3.10:
    1. Read raw body BEFORE any parsing
    2. Verify HMAC signature
    3. Parse event
    4. Check idempotency (already processed?)
    5. Persist webhook event record (BEFORE business logic)
    6. Execute business logic based on event type
    7. Emit audit event
    """
    # Step 1: Read raw body BEFORE parsing
    raw_body = await request.body()

    # Step 2: Verify signature
    signature = request.headers.get("X-Razorpay-Signature", "")
    webhook_secret = settings.RAZORPAY_WEBHOOK_SECRET

    if webhook_secret and webhook_secret != "placeholder_webhook_secret":
        if not verify_webhook_signature(raw_body, signature, webhook_secret):
            logger.warning("webhook signature verification failed")
            raise HTTPException(status_code=400, detail="WEBHOOK_INVALID_SIGNATURE")

    # Step 3: Parse event
    import json
    try:
        event_data = json.loads(raw_body)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="INVALID_JSON")

    event_type = event_data.get("event", "")
    event_payload = event_data.get("payload", {})

    # Extract provider_event_id — prioritize x-razorpay-event-id header per Razorpay documentation
    provider_event_id = (
        request.headers.get("x-razorpay-event-id")
        or request.headers.get("X-Razorpay-Event-Id")
        or event_payload.get("payment", {}).get("entity", {}).get("id")
        or event_payload.get("order", {}).get("entity", {}).get("id")
        or event_data.get("id", "")
        or signature[:40]  # fallback
    )

    # Step 4: Idempotency check
    existing = await db.execute(
        select(WebhookEvent).where(WebhookEvent.provider_event_id == provider_event_id)
    )
    if existing.scalar_one_or_none():
        logger.info("webhook already_processed provider_event_id=%s", provider_event_id)
        return {"status": "already_processed"}

    # Step 5: Persist BEFORE business logic (prevents double-processing)
    webhook_record = WebhookEvent(
        provider_event_id=provider_event_id,
        event_type=event_type,
        payload_json=event_data,
    )
    db.add(webhook_record)
    await db.flush()

    # Step 6: Business logic
    try:
        if event_type == "payment.captured":
            await _handle_payment_captured(event_payload, db)
        elif event_type == "payment.failed":
            await _handle_payment_failed(event_payload, db)
        elif event_type == "order.paid":
            await _handle_order_paid(event_payload, db)
        else:
            logger.info("webhook unhandled event_type=%s", event_type)
    except Exception as exc:
        logger.error("webhook business logic error: %s", exc)
        # Still commit webhook record to prevent re-processing
        await db.commit()
        raise HTTPException(status_code=500, detail=f"WEBHOOK_PROCESSING_ERROR: {exc}")

    # Step 7: Audit
    audit = AuditService(db)
    await audit.record(
        "WEBHOOK_PROCESSED", "webhook_handler",
        {"event_type": event_type, "provider_event_id": provider_event_id},
    )

    await db.commit()
    return {"status": "ok"}


async def _handle_payment_captured(payload: dict, db: AsyncSession) -> None:
    """Handle payment.captured webhook — update payment status to CAPTURED."""
    payment_entity = payload.get("payment", {}).get("entity", {})
    razorpay_payment_id = payment_entity.get("id")
    razorpay_order_id = payment_entity.get("order_id")

    if not razorpay_order_id:
        return

    # Find order by razorpay_order_id
    order_result = await db.execute(
        select(Order).where(Order.razorpay_order_id == razorpay_order_id)
    )
    order = order_result.scalar_one_or_none()
    if not order:
        logger.warning("webhook payment.captured: order not found for razorpay_order_id=%s", razorpay_order_id)
        return

    # Update order status
    await db.execute(
        update(Order).where(Order.id == order.id).values(status="COMPLETED")
    )

    # Update payment record
    await db.execute(
        update(Payment)
        .where(Payment.order_id == order.id)
        .values(
            razorpay_payment_id=razorpay_payment_id,
            status="CAPTURED",
            webhook_received=True,
        )
    )

    # Update journey status
    from datetime import datetime, timezone
    await db.execute(
        update(__import__("app.models", fromlist=["Journey"]).Journey)
        .where(__import__("app.models", fromlist=["Journey"]).Journey.id == order.journey_id)
        .values(
            status="PAYMENT_VERIFIED",
            result="SUCCESS",
            completed_at=datetime.now(timezone.utc),
        )
    )
    logger.info("payment_captured order_id=%s payment_id=%s", order.id, razorpay_payment_id)


async def _handle_payment_failed(payload: dict, db: AsyncSession) -> None:
    """Handle payment.failed webhook — update payment status to FAILED."""
    payment_entity = payload.get("payment", {}).get("entity", {})
    razorpay_order_id = payment_entity.get("order_id")

    if not razorpay_order_id:
        return

    order_result = await db.execute(
        select(Order).where(Order.razorpay_order_id == razorpay_order_id)
    )
    order = order_result.scalar_one_or_none()
    if not order:
        return

    await db.execute(
        update(Order).where(Order.id == order.id).values(status="FAILED")
    )
    await db.execute(
        update(Payment)
        .where(Payment.order_id == order.id)
        .values(status="FAILED", webhook_received=True)
    )
    logger.info("payment_failed order_id=%s", order.id)


async def _handle_order_paid(payload: dict, db: AsyncSession) -> None:
    """Handle order.paid webhook."""
    order_entity = payload.get("order", {}).get("entity", {})
    razorpay_order_id = order_entity.get("id")

    if not razorpay_order_id:
        return

    order_result = await db.execute(
        select(Order).where(Order.razorpay_order_id == razorpay_order_id)
    )
    order = order_result.scalar_one_or_none()
    if order:
        await db.execute(
            update(Order).where(Order.id == order.id).values(status="COMPLETED")
        )
    logger.info("order_paid razorpay_order_id=%s", razorpay_order_id)
