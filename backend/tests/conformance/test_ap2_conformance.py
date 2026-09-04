"""
AP2 Mandate Protocol Conformance Test Suite (Phase 2)

Verifies:
1. Open mandate structure, VCT types, and adapter profile.
2. Canonical checkout hash calculation (RFC 8785 / JCS principles).
3. Amount limit and merchant mismatch enforcement.
4. Tampered checkout rejection (CHECKOUT_HASH_MISMATCH).
5. Mandate signing, status transition to CONSUMED, and verifiable CheckoutReceipt issuance.
6. Replay protection (consumed mandate cannot be reverified or resigned).
"""

import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app


@pytest.mark.asyncio
async def test_ap2_open_mandate_lifecycle():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/ap2/mandates",
            json={
                "merchant_id": "test_merchant_ap2",
                "authorization_id": "auth_test_123",
                "amount_limit_minor": 100000,
                "currency": "INR",
                "purpose": "purchase",
                "constraints": {"category": "electronics"},
                "expires_in_minutes": 15,
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["vct"] == "mandate.checkout.open.1"
        assert data["adapter_profile"] == "AP2 v0.2-aligned experimental adapter"
        assert data["status"] == "VALID"
        assert data["merchant_id"] == "test_merchant_ap2"
        assert data["amount_limit_minor"] == 100000
        assert data["checkout_hash"] is None
        assert data["signature"] is None
        assert len(data["nonce"]) == 64  # 32 bytes hex


@pytest.mark.asyncio
async def test_ap2_constrain_and_verify_canonical_hash():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Open mandate
        res = await client.post(
            "/ap2/mandates",
            json={
                "merchant_id": "merchant_tech",
                "authorization_id": "auth_tech_456",
                "amount_limit_minor": 50000,
                "currency": "INR",
                "purpose": "purchase",
            },
        )
        mandate_id = res.json()["mandate_id"]

        # 2. Constrain mandate
        c_res = await client.patch(
            f"/ap2/mandates/{mandate_id}/constrain",
            json={"constraints": {"sku": "ITEM_99"}},
        )
        assert c_res.status_code == 200
        assert c_res.json()["constraints"]["sku"] == "ITEM_99"

        # 3. Verify mandate with valid checkout
        v_res = await client.post(
            f"/ap2/mandates/{mandate_id}/verify",
            json={
                "amount_minor": 45000,
                "currency": "INR",
                "merchant_id": "merchant_tech",
            },
        )
        assert v_res.status_code == 200
        v_data = v_res.json()
        assert v_data["vct"] == "mandate.checkout.1"
        assert v_data["checkout_hash"] is not None
        assert len(v_data["checkout_hash"]) == 64


@pytest.mark.asyncio
async def test_ap2_tampered_checkout_and_limit_enforcement():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Open mandate with limit 30000
        res = await client.post(
            "/ap2/mandates",
            json={
                "merchant_id": "merchant_safe",
                "authorization_id": "auth_safe_789",
                "amount_limit_minor": 30000,
                "currency": "INR",
            },
        )
        mandate_id = res.json()["mandate_id"]

        # 1. Amount limit exceeded
        over_res = await client.post(
            f"/ap2/mandates/{mandate_id}/verify",
            json={"amount_minor": 35000, "merchant_id": "merchant_safe"},
        )
        assert over_res.status_code == 400
        assert "AMOUNT_LIMIT_EXCEEDED" in over_res.json()["detail"]

        # 2. Merchant mismatch
        mismatch_res = await client.post(
            f"/ap2/mandates/{mandate_id}/verify",
            json={"amount_minor": 20000, "merchant_id": "rogue_merchant"},
        )
        assert mismatch_res.status_code == 400
        assert "MERCHANT_MISMATCH" in mismatch_res.json()["detail"]

        # 3. Valid initial verify
        valid_res = await client.post(
            f"/ap2/mandates/{mandate_id}/verify",
            json={"amount_minor": 20000, "merchant_id": "merchant_safe"},
        )
        assert valid_res.status_code == 200
        original_hash = valid_res.json()["checkout_hash"]

        # 4. Tampered verify attempt (altered amount under existing bound hash)
        tamper_res = await client.post(
            f"/ap2/mandates/{mandate_id}/verify",
            json={"amount_minor": 25000, "merchant_id": "merchant_safe"},
        )
        assert tamper_res.status_code == 400
        assert "CHECKOUT_HASH_MISMATCH" in tamper_res.json()["detail"]


@pytest.mark.asyncio
async def test_ap2_signing_and_receipt_and_replay_protection():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Open
        res = await client.post(
            "/ap2/mandates",
            json={
                "merchant_id": "merchant_pay",
                "authorization_id": "auth_sign_001",
                "amount_limit_minor": 75000,
            },
        )
        mandate_id = res.json()["mandate_id"]

        # 2. Try to sign before verify -> should fail
        premature_sign = await client.post(f"/ap2/mandates/{mandate_id}/sign")
        assert premature_sign.status_code == 400
        assert "must be verified before signing" in premature_sign.json()["detail"]

        # 3. Verify
        await client.post(
            f"/ap2/mandates/{mandate_id}/verify",
            json={"amount_minor": 75000, "merchant_id": "merchant_pay"},
        )

        # 4. Sign
        sign_res = await client.post(f"/ap2/mandates/{mandate_id}/sign")
        assert sign_res.status_code == 200
        sign_data = sign_res.json()
        assert sign_data["status"] == "CONSUMED"
        assert sign_data["signature"] is not None
        assert sign_data["consumed_at"] is not None
        assert sign_data["receipt"] is not None
        receipt = sign_data["receipt"]
        assert receipt["vct"] == "mandate.checkout.receipt.1"
        assert receipt["status"] == "ISSUED"
        assert receipt["receipt_digest"] is not None

        # 5. Fetch receipt endpoint
        receipt_res = await client.get(f"/ap2/mandates/{mandate_id}/receipt")
        assert receipt_res.status_code == 200
        assert receipt_res.json()["receipt_id"] == receipt["receipt_id"]

        # 6. Replay protection: cannot resign consumed mandate
        replay_sign = await client.post(f"/ap2/mandates/{mandate_id}/sign")
        assert replay_sign.status_code == 409
        assert "Cannot sign mandate in CONSUMED state" in replay_sign.json()["detail"]

        # 7. Replay protection: cannot constrain consumed mandate
        replay_constrain = await client.patch(
            f"/ap2/mandates/{mandate_id}/constrain",
            json={"constraints": {"fraud": "true"}},
        )
        assert replay_constrain.status_code == 409

        # 8. Replay protection: cannot reverify consumed mandate
        replay_verify = await client.post(
            f"/ap2/mandates/{mandate_id}/verify",
            json={"amount_minor": 75000},
        )
        assert replay_verify.status_code == 409
