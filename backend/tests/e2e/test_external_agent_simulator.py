"""
External AI Buyer Agent Simulator (E2E Test)

CRITICAL ARCHITECTURAL CONFORMANCE:
- Pure HTTP client only (httpx).
- Zero imports from app internals (NO app.models, NO app.database, NO direct service calls).
- Interacts strictly through public HTTP protocol contracts.

Tests:
1. Happy Path: Complete 8-step journey:
   a. GET /.well-known/agentready.json (discovery)
   b. GET /commerce/products (catalog search)
   c. POST /ap2/mandates (obtain authorization)
   d. POST /acp/checkout_sessions (create checkout session)
   e. POST /checkout/orders (place order under mandate)
   f. POST /payment/verify (complete payment)
   g. POST /acp/checkout_sessions/{id}/complete (session terminal state)
   h. GET /audit/events (verify audit trail)
2. Adversarial Path: Agent attempts to spend more than mandate limit -> rejected.
3. Idempotency Path: Duplicate order submission -> identical order response.
"""

import uuid
import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app


@pytest.mark.asyncio
async def test_external_buyer_happy_path():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Step a: Discovery
        disc_res = await client.get("/.well-known/agentready.json")
        assert disc_res.status_code == 200
        manifest = disc_res.json()
        assert "capabilities" in manifest
        assert manifest["capabilities"]["catalog_search"] is True
        assert manifest["capabilities"]["checkout"] is True
        merchant_id = manifest.get("merchant_id", "runfast-sports")

        # Step b: Catalog Search
        cat_res = await client.get("/commerce/products")
        assert cat_res.status_code == 200
        catalog = cat_res.json()
        assert len(catalog["products"]) > 0
        product = catalog["products"][0]
        variant = product["variants"][0]
        variant_id = variant["variant_id"]
        price_minor = variant["price_minor"]
        assert price_minor > 0

        # Step c: AP2 Mandate Creation (spend authority)
        mandate_limit = price_minor + 50000
        mandate_res = await client.post(
            "/ap2/mandates",
            json={
                "merchant_id": merchant_id,
                "authorization_id": f"auth_ext_{uuid.uuid4().hex[:8]}",
                "amount_limit_minor": mandate_limit,
                "currency": "INR",
                "purpose": "purchase",
                "constraints": {"category": product.get("category", "shoes")},
            },
        )
        assert mandate_res.status_code == 200
        mandate_data = mandate_res.json()
        mandate_id = mandate_data["mandate_id"]
        assert mandate_data["status"] == "VALID"
        assert mandate_data["vct"] == "mandate.checkout.open.1"

        # Step d: ACP Checkout Session Creation
        acp_res = await client.post(
            "/acp/checkout_sessions",
            json={
                "merchant_id": merchant_id,
                "variant_id": variant_id,
                "quantity": 1,
                "amount_minor": price_minor,
                "currency": "INR",
                "mandate_id": mandate_id,
            },
        )
        assert acp_res.status_code == 201
        session_data = acp_res.json()
        session_id = session_data.get("session_id") or session_data.get("id")
        assert session_id is not None
        assert session_data["status"] == "CREATED"

        # Step e: Place Order
        order_key = f"ext_order_{uuid.uuid4().hex}"
        order_res = await client.post(
            "/checkout/orders",
            json={
                "merchant_id": merchant_id,
                "variant_id": variant_id,
                "quantity": 1,
                "amount_minor": price_minor,
                "currency": "INR",
                "mandate_id": mandate_id,
                "idempotency_key": order_key,
            },
        )
        assert order_res.status_code == 200, f"order failed: {order_res.status_code} {order_res.text}"
        order_data = order_res.json()
        order_id = order_data["order_id"]
        assert order_id is not None
        assert order_data["status"] in ("PAYMENT_PENDING", "CREATED", "PAYMENT_UNKNOWN")

        # Step f: Complete Payment Verification
        verify_res = await client.post(
            "/payment/verify",
            json={
                "order_id": order_id,
                "razorpay_payment_id": f"pay_mock_{uuid.uuid4().hex[:10]}",
            },
        )
        assert verify_res.status_code == 200
        verify_data = verify_res.json()
        assert verify_data["status"] == "PAID"

        # Step g: Complete ACP Checkout Session
        complete_res = await client.post(f"/acp/checkout_sessions/{session_id}/complete")
        assert complete_res.status_code == 200
        assert complete_res.json()["status"] == "COMPLETED"

        # Step h: Verify Audit Trail
        audit_res = await client.get("/audit/events?limit=20")
        assert audit_res.status_code == 200
        events = audit_res.json()["events"]
        assert len(events) > 0
        event_types = [e["event_type"] for e in events]
        assert "PAYMENT_VERIFIED" in event_types or "ORDER_CREATED" in event_types


@pytest.mark.asyncio
async def test_external_buyer_adversarial_mandate_exceeded():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Catalog search
        cat_res = await client.get("/commerce/products")
        product = cat_res.json()["products"][0]
        variant = product["variants"][0]

        # Mandate with tight spending cap
        tight_limit = 1000  # 10 INR
        mandate_res = await client.post(
            "/ap2/mandates",
            json={
                "merchant_id": product["merchant_id"],
                "authorization_id": f"auth_tight_{uuid.uuid4().hex[:8]}",
                "amount_limit_minor": tight_limit,
                "currency": "INR",
            },
        )
        mandate_id = mandate_res.json()["mandate_id"]

        # Attempt to order item costing more than 1000 paise
        order_res = await client.post(
            "/checkout/orders",
            json={
                "merchant_id": product["merchant_id"],
                "variant_id": variant["variant_id"],
                "quantity": 1,
                "amount_minor": variant["price_minor"],
                "currency": "INR",
                "mandate_id": mandate_id,
                "idempotency_key": f"adversarial_{uuid.uuid4().hex}",
            },
        )
        # Should be rejected
        assert order_res.status_code in (400, 403)
        assert "MANDATE_LIMIT_EXCEEDED" in order_res.text or "LIMIT" in order_res.text


@pytest.mark.asyncio
async def test_external_buyer_idempotency():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        cat_res = await client.get("/commerce/products")
        product = cat_res.json()["products"][0]
        variant = product["variants"][0]

        mandate_res = await client.post(
            "/ap2/mandates",
            json={
                "merchant_id": product["merchant_id"],
                "authorization_id": f"auth_idempotent_{uuid.uuid4().hex[:8]}",
                "amount_limit_minor": variant["price_minor"] + 100000,
                "currency": "INR",
            },
        )
        mandate_id = mandate_res.json()["mandate_id"]
        idempotency_key = f"idempotent_test_{uuid.uuid4().hex}"

        payload = {
            "merchant_id": product["merchant_id"],
            "variant_id": variant["variant_id"],
            "quantity": 1,
            "amount_minor": variant["price_minor"],
            "currency": "INR",
            "mandate_id": mandate_id,
            "idempotency_key": idempotency_key,
        }

        # Request 1
        res1 = await client.post("/checkout/orders", json=payload)
        assert res1.status_code == 200, f"res1 failed: {res1.status_code} {res1.text}"
        order_id_1 = res1.json()["order_id"]

        # Request 2 (identical duplicate)
        res2 = await client.post("/checkout/orders", json=payload)
        assert res2.status_code == 200
        order_id_2 = res2.json()["order_id"]

        # Must return the same order id and indicate idempotent replay
        assert order_id_1 == order_id_2
        assert res2.json().get("idempotent_replay") is True
