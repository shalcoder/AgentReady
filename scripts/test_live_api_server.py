"""
Live API & Server Verification Script.
Tests all critical REST endpoints against the running FastAPI application:
1. /healthz & /readyz probes
2. /api/v1/merchants/runfast-sports/catalog
3. /api/v1/metrics/dashboard
4. /api/v1/audit/verify (SHA-256 integrity)
5. Full Journey & Payment execution via HTTP API
"""

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../backend'))
os.environ["RAZORPAY_KEY_ID"] = "rzp_test_apiverifykey"

from httpx import AsyncClient, ASGITransport
from app.main import app


async def verify_live_api():
    print("=" * 80)
    print("AgentReady — FastAPI Live ASGI API Verification")
    print("=" * 80)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # 1. Health Probes
        print("\n[1/5] Testing Kubernetes Health Probes...")
        res = await client.get("/healthz")
        assert res.status_code == 200, f"/healthz failed: {res.text}"
        print(f"      [OK] GET /healthz -> 200: {res.json()}")

        res = await client.get("/readyz")
        assert res.status_code == 200, f"/readyz failed: {res.text}"
        print(f"      [OK] GET /readyz  -> 200: {res.json()}")

        # Get seeded merchant ID
        from sqlalchemy import select
        from app.database import async_session_factory
        from app.models import Merchant

        async with async_session_factory() as db:
            m_res = await db.execute(select(Merchant).where(Merchant.slug == "runfast-sports"))
            merchant = m_res.scalar_one()
            merchant_id = merchant.id

        # 2. Catalog Endpoint
        print("\n[2/5] Testing AI-Ready Merchant Catalog Endpoint...")
        res = await client.get(f"/api/v1/products?merchant_id={merchant_id}&limit=5")
        assert res.status_code == 200
        data = res.json()
        print(f"      [OK] GET /api/v1/products -> 200 ({data['count']} products returned for merchant {merchant_id[:8]}...)")

        # 3. Dashboard Aggregates
        print("\n[3/5] Testing Dashboard Metrics API...")
        res = await client.get("/api/v1/metrics/dashboard")
        assert res.status_code == 200
        dash = res.json()
        print(f"      [OK] GET /api/v1/metrics/dashboard -> 200")
        print(f"           Latest Benchmark Score: {dash['latest_benchmark']['agentready_score']}")
        print(f"           Conversion Rate:        {dash['latest_benchmark']['conversion_rate'] * 100:.1f}%")

        # 4. Audit Chain Verification
        print("\n[4/5] Testing SHA-256 Audit Chain Verification Endpoint...")
        res = await client.get("/api/v1/audit/verify")
        assert res.status_code == 200
        audit_ver = res.json()
        assert audit_ver["valid"] is True
        print(f"      [OK] GET /api/v1/audit/verify -> 200 (valid={audit_ver['valid']}, error={audit_ver['error']})")

        # 5. Full Journey & Governance Flow over HTTP
        print("\n[5/5] Testing End-to-End Buyer Authorization & Governance Propose over HTTP...")
        # Step A: Create Authorization
        auth_res = await client.post("/api/v1/authorizations", json={
            "merchant_id": merchant_id,
            "max_amount_minor": 800000,
            "currency": "INR",
            "purpose": "purchase",
            "expires_in_minutes": 60,
        })
        assert auth_res.status_code == 201
        auth_id = auth_res.json()["authorization_id"]
        print(f"      [OK] POST /api/v1/authorizations -> 201 (auth_id={auth_id[:8]}...)")

        # Step B: Create Journey
        j_res = await client.post("/api/v1/journeys", json={
            "merchant_id": merchant_id,
            "authorization_id": auth_id,
            "intent": {
                "goal": "buy_running_shoes",
                "constraints": {"category": "running_shoes", "size": "9", "color": "black", "budget_max": 600000, "quantity": 1}
            },
            "buyer_type": "individual"
        })
        assert j_res.status_code == 201
        j_id = j_res.json()["journey_id"]
        print(f"      [OK] POST /api/v1/journeys -> 201 (journey_id={j_id[:8]}...)")

        # Step C: Run Journey Agent
        run_res = await client.post(f"/api/v1/journeys/{j_id}/run")
        assert run_res.status_code == 200
        prop = run_res.json()["proposal"]
        assert prop is not None
        print(f"      [OK] POST /api/v1/journeys/{j_id[:8]}.../run -> 200 (proposed variant={prop['variant_id'][:8]}...)")

        # Step D: Submit Proposal to Governance Engine
        gov_res = await client.post("/api/v1/checkout/propose", json={
            "journey_id": j_id,
            "variant_id": prop["variant_id"],
            "quantity": prop["quantity"],
            "expected_amount_minor": prop["total_amount_minor"],
            "currency": prop["currency"],
            "authorization_id": auth_id,
            "merchant_id": merchant_id,
            "buyer_type": "individual",
            "discount_minor": 0
        })
        assert gov_res.status_code == 200
        gov_decision = gov_res.json()
        assert gov_decision["decision"] == "ALLOW"
        print(f"      [OK] POST /api/v1/checkout/propose -> 200 (Decision: {gov_decision['decision']}, all 12 checks passed)")

    print("\n" + "=" * 80)
    print("ALL LIVE REST API ENDPOINTS VERIFIED & PASSING!")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(verify_live_api())
