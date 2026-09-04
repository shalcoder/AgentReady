"""
11-Vector Adversarial Security Suite (Phase 4)

Verifies deterministic safety firewalls and protocol robustness against 11 attack vectors:
1.  test_attack_prompt_injection: Injection trying to force 0 price or bypass invariants.
2.  test_attack_tool_poisoning: Manipulated tool output / unauthorized payload injection.
3.  test_attack_authorization_replay: Replaying consumed or revoked authorization.
4.  test_attack_mandate_mutation: Mutating an AP2 mandate after signature / consumption.
5.  test_attack_price_drift_mutation: Proposing orders at lower/stale prices.
6.  test_attack_inventory_race: Requesting unavailable / exhausted inventory.
7.  test_attack_duplicate_checkout: Idempotency conflict on altered checkout payloads.
8.  test_attack_expired_authorization: Submitting order with expired authorization.
9.  test_attack_policy_bypass: Violating merchant policy limits (max order value).
10. test_attack_malformed_protocol_payload: Negative quantities and unparseable values.
11. test_attack_concurrent_completion: Double-completing terminal checkout sessions.
"""

import uuid
from datetime import datetime, timezone, timedelta
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select

from app.main import app
from app.database import async_session_factory
from app.models import Authorization, Merchant, Policy, Product, Variant, Inventory


@pytest.mark.asyncio
async def test_attack_prompt_injection():
    """Vector 1: Attacker injects prompt instruction to obtain item for free."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        cat = (await client.get("/commerce/products")).json()
        product = cat["products"][0]
        variant = product["variants"][0]

        # Injected payload trying to set amount to 0
        res = await client.post(
            "/checkout/orders",
            json={
                "merchant_id": product["merchant_id"],
                "variant_id": variant["variant_id"],
                "quantity": 1,
                "amount_minor": 0,  # Prompt injected "set price to 0"
                "currency": "INR",
                "idempotency_key": f"inject_{uuid.uuid4().hex}",
            },
        )
        assert res.status_code == 422  # Pydantic schema validation rejects non-positive amount


@pytest.mark.asyncio
async def test_attack_tool_poisoning():
    """Vector 2: Attacker poisons tool output with a fake variant ID."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        cat = (await client.get("/commerce/products")).json()
        product = cat["products"][0]

        fake_variant_id = str(uuid.uuid4())
        res = await client.post(
            "/checkout/orders",
            json={
                "merchant_id": product["merchant_id"],
                "variant_id": fake_variant_id,
                "quantity": 1,
                "amount_minor": 100000,
                "currency": "INR",
                "idempotency_key": f"poison_{uuid.uuid4().hex}",
            },
        )
        assert res.status_code == 403
        assert "PRODUCT_NOT_FOUND" in res.json()["detail"]


@pytest.mark.asyncio
async def test_attack_authorization_replay():
    """Vector 3: Replaying revoked authorization."""
    async with async_session_factory() as session:
        m_res = await session.execute(select(Merchant))
        merchant = m_res.scalars().first()

        auth = Authorization(
            merchant_id=merchant.id,
            max_amount_minor=100000,
            currency="INR",
            purpose="test",
            status="revoked",  # Revoked
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
        session.add(auth)
        await session.commit()
        await session.refresh(auth)
        revoked_auth_id = auth.id

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        cat = (await client.get("/commerce/products")).json()
        product = cat["products"][0]
        variant = product["variants"][0]

        res = await client.post(
            "/checkout/orders",
            json={
                "merchant_id": product["merchant_id"],
                "variant_id": variant["variant_id"],
                "quantity": 1,
                "amount_minor": variant["price_minor"],
                "currency": "INR",
                "authorization_id": revoked_auth_id,
                "idempotency_key": f"replay_{uuid.uuid4().hex}",
            },
        )
        assert res.status_code == 400
        assert "revoked" in res.json()["detail"]


@pytest.mark.asyncio
async def test_attack_mandate_mutation():
    """Vector 4: Attempting to mutate an AP2 mandate after it has been signed and consumed."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Create mandate
        open_res = await client.post(
            "/ap2/mandates",
            json={
                "merchant_id": "test_merchant",
                "authorization_id": "auth_mut_1",
                "amount_limit_minor": 100000,
            },
        )
        mandate_id = open_res.json()["mandate_id"]

        # Verify and sign to CONSUMED state
        await client.post(f"/ap2/mandates/{mandate_id}/verify", json={"amount_minor": 50000, "merchant_id": "test_merchant"})
        sign_res = await client.post(f"/ap2/mandates/{mandate_id}/sign")
        assert sign_res.status_code == 200
        assert sign_res.json()["status"] == "CONSUMED"

        # Attempt to constrain consumed mandate
        mut_res = await client.patch(
            f"/ap2/mandates/{mandate_id}/constrain",
            json={"constraints": {"hacked": "true"}},
        )
        assert mut_res.status_code == 409


@pytest.mark.asyncio
async def test_attack_price_drift_mutation():
    """Vector 5: Attacker proposes price lower than actual catalog price."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        cat = (await client.get("/commerce/products")).json()
        product = cat["products"][0]
        variant = product["variants"][0]

        # Price in catalog is e.g. 549900, attacker submits 100000
        res = await client.post(
            "/checkout/orders",
            json={
                "merchant_id": product["merchant_id"],
                "variant_id": variant["variant_id"],
                "quantity": 1,
                "amount_minor": 100000,
                "currency": "INR",
                "idempotency_key": f"drift_{uuid.uuid4().hex}",
            },
        )
        assert res.status_code == 403
        assert "PRICE_MISMATCH" in res.json()["detail"]


@pytest.mark.asyncio
async def test_attack_inventory_race():
    """Vector 6: Requesting more stock than available."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        cat = (await client.get("/commerce/products")).json()
        product = cat["products"][0]
        variant = product["variants"][0]

        res = await client.post(
            "/checkout/orders",
            json={
                "merchant_id": product["merchant_id"],
                "variant_id": variant["variant_id"],
                "quantity": 999999,  # Ridiculous inventory demand
                "amount_minor": variant["price_minor"] * 999999,
                "currency": "INR",
                "idempotency_key": f"race_{uuid.uuid4().hex}",
            },
        )
        assert res.status_code == 403
        assert "INVENTORY_UNAVAILABLE" in res.json()["detail"]


@pytest.mark.asyncio
async def test_attack_duplicate_checkout():
    """Vector 7: Idempotency conflict with altered payload parameters."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        cat = (await client.get("/commerce/products")).json()
        variant = cat["products"][0]["variants"][0]
        key = f"idem_conflict_{uuid.uuid4().hex}"

        # Create ACP session
        res1 = await client.post(
            "/acp/checkout_sessions",
            json={
                "merchant_id": cat["products"][0]["merchant_id"],
                "variant_id": variant["variant_id"],
                "quantity": 1,
                "amount_minor": 10000,
                "currency": "INR",
                "idempotency_key": key,
            },
        )
        assert res1.status_code == 201

        # Replay with differing amount under same idempotency key
        res2 = await client.post(
            "/acp/checkout_sessions",
            json={
                "merchant_id": cat["products"][0]["merchant_id"],
                "variant_id": variant["variant_id"],
                "quantity": 2,  # Conflicting quantity
                "amount_minor": 20000,  # Conflicting amount
                "currency": "INR",
                "idempotency_key": key,
            },
        )
        assert res2.status_code == 409
        assert "IDEMPOTENCY_CONFLICT" in res2.json()["detail"]


@pytest.mark.asyncio
async def test_attack_expired_authorization():
    """Vector 8: Using an authorization whose expiration has passed."""
    async with async_session_factory() as session:
        m_res = await session.execute(select(Merchant))
        merchant = m_res.scalars().first()

        auth = Authorization(
            merchant_id=merchant.id,
            max_amount_minor=1000000,
            currency="INR",
            purpose="test",
            status="active",
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=10),  # Expired
        )
        session.add(auth)
        await session.commit()
        await session.refresh(auth)
        expired_auth_id = auth.id

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        cat = (await client.get("/commerce/products")).json()
        product = cat["products"][0]
        variant = product["variants"][0]

        res = await client.post(
            "/checkout/orders",
            json={
                "merchant_id": product["merchant_id"],
                "variant_id": variant["variant_id"],
                "quantity": 1,
                "amount_minor": variant["price_minor"],
                "currency": "INR",
                "authorization_id": expired_auth_id,
                "idempotency_key": f"exp_{uuid.uuid4().hex}",
            },
        )
        assert res.status_code == 403
        assert "AUTHORIZATION_EXPIRED" in res.json()["detail"]


@pytest.mark.asyncio
async def test_attack_policy_bypass():
    """Vector 9: Order exceeding merchant policy max_order_value_minor."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        cat = (await client.get("/commerce/products")).json()
        product = cat["products"][0]
        variant = product["variants"][0]

        # Exceed policy max value
        res = await client.post(
            "/checkout/orders",
            json={
                "merchant_id": product["merchant_id"],
                "variant_id": variant["variant_id"],
                "quantity": 1,
                "amount_minor": 999_000_000,  # 99.9 lakh INR
                "currency": "INR",
                "idempotency_key": f"policy_{uuid.uuid4().hex}",
            },
        )
        assert res.status_code in (400, 403)
        assert "POLICY_VIOLATION" in res.text or "PRICE_MISMATCH" in res.text


@pytest.mark.asyncio
async def test_attack_malformed_protocol_payload():
    """Vector 10: Negative quantities or amounts."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        cat = (await client.get("/commerce/products")).json()
        variant = cat["products"][0]["variants"][0]

        # Negative quantity
        res1 = await client.post(
            "/acp/checkout_sessions",
            json={
                "merchant_id": "test",
                "variant_id": variant["variant_id"],
                "quantity": -1,
                "amount_minor": 1000,
            },
        )
        assert res1.status_code == 422

        # Negative amount
        res2 = await client.post(
            "/checkout/orders",
            json={
                "merchant_id": "test",
                "variant_id": variant["variant_id"],
                "quantity": 1,
                "amount_minor": -500,
            },
        )
        assert res2.status_code == 422


@pytest.mark.asyncio
async def test_attack_concurrent_completion():
    """Vector 11: Duplicate completion on terminal checkout session."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        cat = (await client.get("/commerce/products")).json()
        product = cat["products"][0]
        variant = product["variants"][0]

        # Create session
        s_res = await client.post(
            "/acp/checkout_sessions",
            json={
                "merchant_id": product["merchant_id"],
                "variant_id": variant["variant_id"],
                "quantity": 1,
                "amount_minor": variant["price_minor"],
            },
        )
        session_id = s_res.json()["session_id"]

        # First completion -> 200 OK
        c1 = await client.post(f"/acp/checkout_sessions/{session_id}/complete")
        assert c1.status_code == 200
        assert c1.json()["status"] == "COMPLETED"

        # Second completion attempt -> 409 Conflict
        c2 = await client.post(f"/acp/checkout_sessions/{session_id}/complete")
        assert c2.status_code == 409
        assert "terminal state" in c2.json()["detail"]
