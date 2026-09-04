"""
Integration Tests for AP2 (Authorization Protocol 2) Mandate Lifecycle (CTO #13, #14, #26, #28)

Verifies:
1. Mandate Open: Returns vct='mandate.checkout.open.1' and status='VALID'.
2. Mandate Constrain: Narrows policy constraints.
3. Cryptographic Binding & Hash Generation: Computes deterministic checkout hash.
4. Tampered Checkout Test (CTO #28):
   - Valid checkout: ₹5,499, size 9, black.
   - Tampered checkout: ₹6,499 (amount changed without updating mandate).
   - Expected: CHECKOUT_HASH_MISMATCH / AMOUNT_LIMIT_EXCEEDED -> REJECT.
5. Mandate Sign & Consume: Produces Verifiable CheckoutReceipt (vct='mandate.checkout.receipt.1').
6. Double-spending / Replay Protection: Signing an already consumed mandate is REJECTED.
"""

import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app
from app.database import async_session_factory
from app.models import Merchant, Authorization


@pytest.fixture
async def setup_ap2_merchant():
    """Ensure a demo merchant and authorization exist in database."""
    async with async_session_factory() as db:
        from sqlalchemy import select
        m_res = await db.execute(select(Merchant).limit(1))
        merchant = m_res.scalar_one_or_none()
        if not merchant:
            merchant = Merchant(name="AP2 Test Merchant", slug="ap2-test", currency="INR")
            db.add(merchant)
            await db.flush()

        auth_res = await db.execute(select(Authorization).limit(1))
        auth = auth_res.scalar_one_or_none()
        if not auth:
            auth = Authorization(
                merchant_id=merchant.id,
                buyer_id="buyer-ap2-001",
                max_amount_minor=1000000,
                currency="INR",
                signature="test-sig",
                status="ACTIVE",
            )
            db.add(auth)
            await db.flush()

        await db.commit()
        return merchant.id, auth.id


@pytest.mark.asyncio
async def test_ap2_full_mandate_lifecycle(setup_ap2_merchant):
    merchant_id, auth_id = setup_ap2_merchant

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Step 1: Open Mandate
        open_resp = await client.post(
            "/ap2/mandates",
            json={
                "merchant_id": merchant_id,
                "authorization_id": auth_id,
                "amount_limit_minor": 600000,  # ₹6,000 cap
                "currency": "INR",
                "purpose": "purchase",
                "constraints": {"category": "shoes", "size": "9"},
                "expires_in_minutes": 30,
            },
        )
        assert open_resp.status_code == 200, open_resp.text
        mandate = open_resp.json()
        mandate_id = mandate["mandate_id"]
        assert mandate["vct"] == "mandate.checkout.open.1"
        assert mandate["status"] == "VALID"
        assert mandate["amount_limit_minor"] == 600000
        assert mandate["checkout_hash"] is None

        # Step 2: Constrain Mandate
        constrain_resp = await client.patch(
            f"/ap2/mandates/{mandate_id}/constrain",
            json={"constraints": {"color": "black"}},
        )
        assert constrain_resp.status_code == 200
        constrained = constrain_resp.json()
        assert constrained["constraints"]["color"] == "black"

        # Step 3: Verify and Cryptographically Bind Checkout
        verify_resp = await client.post(
            f"/ap2/mandates/{mandate_id}/verify",
            json={
                "amount_minor": 549900,  # ₹5,499
                "currency": "INR",
                "merchant_id": merchant_id,
            },
        )
        assert verify_resp.status_code == 200
        verified = verify_resp.json()
        assert verified["checkout_hash"] is not None
        assert verified["vct"] == "mandate.checkout.1"

        # Step 4: Sign and Consume Mandate -> Issues CheckoutReceipt
        sign_resp = await client.post(f"/ap2/mandates/{mandate_id}/sign")
        assert sign_resp.status_code == 200
        consumed = sign_resp.json()
        assert consumed["status"] == "CONSUMED"
        assert consumed["signature"] is not None
        assert consumed["receipt"] is not None
        assert consumed["receipt"]["vct"] == "mandate.checkout.receipt.1"
        assert consumed["receipt"]["status"] == "ISSUED"

        # Step 5: Fetch Receipt via dedicated endpoint
        receipt_resp = await client.get(f"/ap2/mandates/{mandate_id}/receipt")
        assert receipt_resp.status_code == 200
        receipt = receipt_resp.json()
        assert receipt["mandate_id"] == mandate_id
        assert receipt["vct"] == "mandate.checkout.receipt.1"

        # Step 6: Double-signing replay rejection
        replay_resp = await client.post(f"/ap2/mandates/{mandate_id}/sign")
        assert replay_resp.status_code == 409  # Cannot sign CONSUMED mandate


@pytest.mark.asyncio
async def test_ap2_tampered_checkout_rejection(setup_ap2_merchant):
    """
    CRITICAL CTO TEST (#28):
    Take valid checkout: ₹5,499, size 9, black.
    Bind valid mandate (cap ₹6,000).
    Then tamper checkout price: ₹5,499 -> ₹6,499 (or attempt to verify tampered amount).
    Expected: REJECT due to AMOUNT_LIMIT_EXCEEDED or CHECKOUT_HASH_MISMATCH.
    """
    merchant_id, auth_id = setup_ap2_merchant

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Open mandate with ₹6,000 cap
        open_resp = await client.post(
            "/ap2/mandates",
            json={
                "merchant_id": merchant_id,
                "authorization_id": auth_id,
                "amount_limit_minor": 600000,
                "currency": "INR",
            },
        )
        mandate_id = open_resp.json()["mandate_id"]

        # 1. Bind valid checkout of ₹5,499
        verify_resp = await client.post(
            f"/ap2/mandates/{mandate_id}/verify",
            json={"amount_minor": 549900, "currency": "INR"},
        )
        assert verify_resp.status_code == 200

        # 2. Tamper: Attempt verification with modified amount ₹6,499
        tamper_resp = await client.post(
            f"/ap2/mandates/{mandate_id}/verify",
            json={"amount_minor": 649900, "currency": "INR"},
        )
        # Should be rejected because 649900 > 600000 (AMOUNT_LIMIT_EXCEEDED)
        assert tamper_resp.status_code == 400
        assert "AMOUNT_LIMIT_EXCEEDED" in tamper_resp.json()["detail"]
