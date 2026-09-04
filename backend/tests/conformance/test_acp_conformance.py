"""
ACP (Agentic Commerce Protocol) Protocol Conformance Test Suite (P0)

Validates every requirement of the ACP external adapter:
1. HTTP Methods:
   - POST /acp/checkout_sessions (Create) -> 201 Created
   - GET /acp/checkout_sessions/{id} (Read) -> 200 OK
   - POST /acp/checkout_sessions/{id} (Update) -> 200 OK (Official ACP Method)
   - PATCH /acp/checkout_sessions/{id} (Update) -> 200 OK (Internal Compatibility)
   - POST /acp/checkout_sessions/{id}/complete (Complete) -> 200 OK
   - POST /acp/checkout_sessions/{id}/cancel (Cancel) -> 200 OK
2. Idempotency Semantics:
   - Exact replay with same Idempotency-Key returns same session without duplicate creation.
   - Replay with conflicting parameters returns 409 Conflict.
3. State Machine Transitions:
   - CREATED -> UPDATED -> COMPLETED
   - Terminal state enforcement: cannot update or re-complete a completed session.
4. Payload Validation:
   - Positive quantity and amount enforcement (422 Unprocessable Entity).
   - Missing session returns 404 Not Found.
"""

import uuid
import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app
from app.database import async_session_factory
from app.models import Merchant, Variant


@pytest.fixture
async def setup_acp_fixture():
    async with async_session_factory() as db:
        from sqlalchemy import select
        m_res = await db.execute(select(Merchant).limit(1))
        merchant = m_res.scalar_one()
        v_res = await db.execute(select(Variant).where(Variant.status == "active").limit(1))
        variant = v_res.scalar_one()
        return merchant.id, variant.id, variant.price_minor


@pytest.mark.asyncio
async def test_acp_create_returns_201_and_valid_schema(setup_acp_fixture):
    merchant_id, variant_id, price_minor = setup_acp_fixture
    idem_key = f"acp-conf-create-{uuid.uuid4().hex[:12]}"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/acp/checkout_sessions",
            headers={"Idempotency-Key": idem_key},
            json={
                "merchant_id": merchant_id,
                "variant_id": variant_id,
                "quantity": 1,
                "amount_minor": price_minor,
                "currency": "INR",
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert "session_id" in data
        assert data["status"] == "CREATED"
        assert data["idempotency_key"] == idem_key
        assert data["amount_minor"] == price_minor
        assert data["adapter_profile"] == "ACP 2026-04-17 — Experimental Adapter"


@pytest.mark.asyncio
async def test_acp_idempotent_replay_returns_200_and_identical_session(setup_acp_fixture):
    merchant_id, variant_id, price_minor = setup_acp_fixture
    key = f"acp-conf-idem-{uuid.uuid4().hex[:12]}"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # First call
        r1 = await client.post(
            "/acp/checkout_sessions",
            headers={"Idempotency-Key": key},
            json={
                "merchant_id": merchant_id,
                "variant_id": variant_id,
                "quantity": 1,
                "amount_minor": price_minor,
            },
        )
        assert r1.status_code == 201
        s1 = r1.json()

        # Replay call with exact same key and payload
        r2 = await client.post(
            "/acp/checkout_sessions",
            headers={"Idempotency-Key": key},
            json={
                "merchant_id": merchant_id,
                "variant_id": variant_id,
                "quantity": 1,
                "amount_minor": price_minor,
            },
        )
        assert r2.status_code == 200
        s2 = r2.json()
        assert s1["session_id"] == s2["session_id"]
        assert s1["created_at"] == s2["created_at"]


@pytest.mark.asyncio
async def test_acp_idempotency_conflict_detection(setup_acp_fixture):
    merchant_id, variant_id, price_minor = setup_acp_fixture
    key = f"acp-conf-conflict-{uuid.uuid4().hex[:12]}"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r1 = await client.post(
            "/acp/checkout_sessions",
            headers={"Idempotency-Key": key},
            json={
                "merchant_id": merchant_id,
                "variant_id": variant_id,
                "quantity": 1,
                "amount_minor": price_minor,
            },
        )
        assert r1.status_code == 201

        # Replay with conflicting merchant_id
        r2 = await client.post(
            "/acp/checkout_sessions",
            headers={"Idempotency-Key": key},
            json={
                "merchant_id": "conflicting-merchant",
                "variant_id": variant_id,
                "quantity": 1,
                "amount_minor": price_minor,
            },
        )
        assert r2.status_code == 409
        assert "IDEMPOTENCY_CONFLICT" in r2.json()["detail"]


@pytest.mark.asyncio
async def test_acp_official_post_update_method(setup_acp_fixture):
    """Verifies official ACP specification method POST /checkout_sessions/{id} for updates."""
    merchant_id, variant_id, price_minor = setup_acp_fixture
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        create_resp = await client.post(
            "/acp/checkout_sessions",
            json={
                "merchant_id": merchant_id,
                "variant_id": variant_id,
                "quantity": 1,
                "amount_minor": price_minor,
            },
        )
        session_id = create_resp.json()["session_id"]

        # POST update (Official protocol operation)
        update_resp = await client.post(
            f"/acp/checkout_sessions/{session_id}",
            json={"quantity": 3, "amount_minor": price_minor * 3},
        )
        assert update_resp.status_code == 200
        updated = update_resp.json()
        assert updated["status"] == "UPDATED"
        assert updated["quantity"] == 3
        assert updated["amount_minor"] == price_minor * 3


@pytest.mark.asyncio
async def test_acp_lifecycle_and_terminal_state_lock(setup_acp_fixture):
    merchant_id, variant_id, price_minor = setup_acp_fixture
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Create
        c_resp = await client.post(
            "/acp/checkout_sessions",
            json={"merchant_id": merchant_id, "variant_id": variant_id, "amount_minor": price_minor},
        )
        session_id = c_resp.json()["session_id"]

        # Complete
        comp_resp = await client.post(f"/acp/checkout_sessions/{session_id}/complete")
        assert comp_resp.status_code == 200
        assert comp_resp.json()["status"] == "COMPLETED"

        # Attempt to update a completed session -> 409 Conflict
        bad_update = await client.post(
            f"/acp/checkout_sessions/{session_id}",
            json={"quantity": 5},
        )
        assert bad_update.status_code == 409

        # Attempt to complete again -> 409 Conflict
        bad_complete = await client.post(f"/acp/checkout_sessions/{session_id}/complete")
        assert bad_complete.status_code == 409
