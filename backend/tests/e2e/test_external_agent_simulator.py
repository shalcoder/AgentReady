"""
External AI Buyer Agent Simulator (E2E Test)

DUAL-MODE ACCEPTANCE ARCHITECTURE:
- Suite A: Pure Protocol / API E2E (HTTP client tests Discovery -> Catalog -> AP2 -> ACP -> Order Creation -> Session Ready)
- Suite B: Razorpay Test Payment Verification (Cryptographic HMAC-SHA256 signature verification via Razorpay SDK + Audit)
- Suite C: Mid-Flight Price Drift Failure & Commerce Rescue Recovery
- Suite D: Adversarial Mandate Limit Exceeded & Idempotent Replay
"""

import hashlib
import hmac
import uuid
import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.config import settings


@pytest.mark.asyncio
async def test_external_buyer_protocol_api_e2e():
    """
    SUITE A: Pure Protocol / API E2E
    Validates machine-to-machine external AI buyer interaction without browser UI:
    Discovery -> Catalog Search -> AP2 Mandate -> ACP Session -> Order Placement under 12-check Governance.
    """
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

        # Step c: AP2 Mandate Creation (bounded spend authority)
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

        # Step e: Place Order under Governance Gate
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

        # Step f: Check Test Credential Provider
        cred_res = await client.get("/api/v1/test/payment-credentials")
        assert cred_res.status_code == 200
        cred_data = cred_res.json()
        assert cred_data["environment"] == "RAZORPAY_TEST"
        assert cred_data["display_value"] == "success@razorpay"
        assert cred_data["real_money"] is False

        # Step g: Check Checkout Session configuration
        checkout_sess_res = await client.post(
            "/payment/checkout-session",
            json={"order_id": order_id},
        )
        assert checkout_sess_res.status_code == 200
        cs_data = checkout_sess_res.json()
        assert cs_data["key_id"].startswith("rzp_test_")
        assert cs_data["order_id"] == order_id
        assert cs_data["amount_minor"] == price_minor


@pytest.mark.asyncio
async def test_external_buyer_payment_verification_e2e():
    """
    SUITE B: Razorpay Test Payment Verification
    Tests server-side cryptographic signature verification via Razorpay SDK:
    Submits authentic HMAC-SHA256 signature, asserts PAID state, and verifies audit trail.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Create an order
        cat_res = await client.get("/commerce/products")
        product = cat_res.json()["products"][0]
        variant = product["variants"][0]

        order_res = await client.post(
            "/checkout/orders",
            json={
                "merchant_id": product["merchant_id"],
                "variant_id": variant["variant_id"],
                "quantity": 1,
                "amount_minor": variant["price_minor"],
                "currency": "INR",
                "idempotency_key": f"order_verif_{uuid.uuid4().hex}",
            },
        )
        assert order_res.status_code == 200
        order_data = order_res.json()
        order_id = order_data["order_id"]
        razorpay_order_id = order_data.get("razorpay_order_id") or f"order_{uuid.uuid4().hex[:14]}"

        # Compute authentic Razorpay test HMAC-SHA256 signature
        test_payment_id = f"pay_{uuid.uuid4().hex[:14]}"
        expected_payload = f"{razorpay_order_id}|{test_payment_id}"
        valid_signature = hmac.new(
            settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
            expected_payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        # Submit valid signature to /payment/verify
        verify_res = await client.post(
            "/payment/verify",
            json={
                "order_id": order_id,
                "razorpay_order_id": razorpay_order_id,
                "razorpay_payment_id": test_payment_id,
                "razorpay_signature": valid_signature,
            },
        )
        assert verify_res.status_code == 200, f"verification failed: {verify_res.status_code} {verify_res.text}"
        v_data = verify_res.json()
        assert v_data["status"] == "PAID"
        assert v_data["signature_verified"] is True
        assert v_data["payment_id"] == test_payment_id

        # Verify audit trail records the verified signature
        audit_res = await client.get(f"/audit/events?order_id={order_id}&limit=10")
        assert audit_res.status_code == 200
        events = audit_res.json()["events"]
        event_types = [e["event_type"] for e in events]
        assert "PAYMENT_SIGNATURE_VERIFIED" in event_types
        assert "PAYMENT_CAPTURED" in event_types


@pytest.mark.asyncio
async def test_external_buyer_tampered_signature_rejected():
    """Adversarial Test: Tampered signature must be rejected with 400."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        cat_res = await client.get("/commerce/products")
        product = cat_res.json()["products"][0]
        variant = product["variants"][0]

        order_res = await client.post(
            "/checkout/orders",
            json={
                "merchant_id": product["merchant_id"],
                "variant_id": variant["variant_id"],
                "quantity": 1,
                "amount_minor": variant["price_minor"],
                "currency": "INR",
                "idempotency_key": f"order_tamper_{uuid.uuid4().hex}",
            },
        )
        order_data = order_res.json()
        order_id = order_data["order_id"]

        # Submit tampered/fake signature
        verify_res = await client.post(
            "/payment/verify",
            json={
                "order_id": order_id,
                "razorpay_payment_id": f"pay_{uuid.uuid4().hex[:14]}",
                "razorpay_signature": "0000000000000000000000000000000000000000000000000000000000000000",
            },
        )
        assert verify_res.status_code == 400
        assert "SIGNATURE_VERIFICATION_FAILED" in verify_res.text


@pytest.mark.asyncio
async def test_midflight_price_drift_and_rescue_flow():
    """
    SUITE C: Price Drift Failure & Rescue Recovery
    Mutates price mid-flight -> Payment Gate blocks without Razorpay order ->
    Failure Analyst diagnoses -> Commerce Rescue recommends alternative candidate.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Trigger price drift simulation
        drift_res = await client.post("/api/v1/demo/failure/price-drift")
        assert drift_res.status_code == 200
        drift_data = drift_res.json()

        assert drift_data["failure_type"] == "PRICE_MISMATCH"
        assert "PAYMENT_BLOCKED_PRICE_DRIFT" in drift_data["payment_gate_action"]
        assert drift_data["failure_analyst_diagnosis"]["root_cause"] == "PRICE_DRIFT_DETECTED"
        assert drift_data["rescue_recommendation"]["action"] == "ALTERNATIVE_PRODUCT_PROPOSED"
        assert drift_data["mutated_price_minor"] > drift_data["original_price_minor"]

        # Reset demo prices
        reset_res = await client.post("/api/v1/demo/reset-prices")
        assert reset_res.status_code == 200
        assert reset_res.json()["status"] == "RESET_SUCCESSFUL"


@pytest.mark.asyncio
async def test_external_buyer_adversarial_mandate_exceeded():
    """Adversarial: Spending more than AP2 mandate limit must be rejected."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        cat_res = await client.get("/commerce/products")
        product = cat_res.json()["products"][0]
        variant = product["variants"][0]

        # Mandate with tight spending cap (10 INR)
        tight_limit = 1000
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
        assert order_res.status_code in (400, 403)
        assert "MANDATE_LIMIT_EXCEEDED" in order_res.text or "LIMIT" in order_res.text


@pytest.mark.asyncio
async def test_external_buyer_idempotency():
    """Idempotency: Replaying duplicate order must return identical existing order."""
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
        assert res1.status_code == 200
        order_id_1 = res1.json()["order_id"]

        # Request 2 (identical duplicate)
        res2 = await client.post("/checkout/orders", json=payload)
        assert res2.status_code == 200
        order_id_2 = res2.json()["order_id"]

        # Must return the same order id and indicate idempotent replay
        assert order_id_1 == order_id_2
        assert res2.json().get("idempotent_replay") is True
