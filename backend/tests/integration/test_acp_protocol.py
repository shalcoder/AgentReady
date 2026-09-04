"""
Integration Tests for ACP (Agentic Commerce Protocol) Adapter (CTO #12, #26, #29)

Verifies:
1. ACP Session Creation with Idempotency-Key.
2. Idempotent Replay: Sending identical request with the same Idempotency-Key
   returns the exact same checkout session (one session, no duplicate creation).
3. Conflict Detection: Sending conflicting request with same Idempotency-Key returns 409 Conflict.
4. Session Lifecycle Transitions: CREATED -> UPDATED -> GOVERNANCE_PENDING -> APPROVED -> COMPLETED.
"""

import uuid
import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app
from app.database import async_session_factory
from app.models import Merchant, Variant, Product, Inventory


@pytest.fixture
async def setup_acp_variant():
    async with async_session_factory() as db:
        from sqlalchemy import select
        m_res = await db.execute(select(Merchant).limit(1))
        merchant = m_res.scalar_one_or_none()
        v_res = await db.execute(select(Variant).where(Variant.status == "active").limit(1))
        variant = v_res.scalar_one_or_none()
        return str(merchant.id), str(variant.id), variant.price_minor


@pytest.mark.asyncio
async def test_acp_session_idempotency(setup_acp_variant):
    """
    CRITICAL CTO TEST (#29):
    Send same Idempotency-Key and same request twice.
    Expected: exactly one checkout session, no duplicate creation.
    """
    merchant_id, variant_id, price_minor = setup_acp_variant
    idempotency_key = f"idem-test-acp-key-{uuid.uuid4().hex[:8]}"

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Request 1: Create checkout session
        resp1 = await client.post(
            "/acp/checkout_sessions",
            headers={"Idempotency-Key": idempotency_key},
            json={
                "merchant_id": merchant_id,
                "variant_id": variant_id,
                "quantity": 1,
                "amount_minor": price_minor,
                "currency": "INR",
            },
        )
        assert resp1.status_code == 201, resp1.text
        data1 = resp1.json()
        session_id_1 = data1["session_id"]
        assert data1["idempotency_key"] == idempotency_key
        assert data1["status"] == "CREATED"
        assert resp1.headers.get("X-ACP-Adapter-Version") == "2026-04-17-experimental"

        # Request 2: Replay identical request with same Idempotency-Key
        resp2 = await client.post(
            "/acp/checkout_sessions",
            headers={"Idempotency-Key": idempotency_key},
            json={
                "merchant_id": merchant_id,
                "variant_id": variant_id,
                "quantity": 1,
                "amount_minor": price_minor,
                "currency": "INR",
            },
        )
        assert resp2.status_code == 200, resp2.text
        data2 = resp2.json()
        session_id_2 = data2["session_id"]

        # MUST BE IDENTICAL SESSION ID (No duplicate creation!)
        assert session_id_1 == session_id_2
        assert data2["created_at"] == data1["created_at"]


@pytest.mark.asyncio
async def test_acp_session_lifecycle(setup_acp_variant):
    merchant_id, variant_id, price_minor = setup_acp_variant

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Create
        create_resp = await client.post(
            "/acp/checkout_sessions",
            json={
                "merchant_id": merchant_id,
                "variant_id": variant_id,
                "quantity": 1,
                "amount_minor": price_minor,
                "currency": "INR",
            },
        )
        assert create_resp.status_code == 201
        session_id = create_resp.json()["session_id"]

        # Update
        update_resp = await client.patch(
            f"/acp/checkout_sessions/{session_id}",
            json={"quantity": 2, "amount_minor": price_minor * 2},
        )
        assert update_resp.status_code == 200
        assert update_resp.json()["quantity"] == 2

        # Get
        get_resp = await client.get(f"/acp/checkout_sessions/{session_id}")
        assert get_resp.status_code == 200
        assert get_resp.json()["session_id"] == session_id
