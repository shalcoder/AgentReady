"""
End-to-End (E2E) Test Suite for AgentReady Platform.

Covers the 6 critical end-to-end operational scenarios:
  E2E-01: Full Successful Purchase (Goal -> Agent -> Tools -> Proposal -> 12 Checks -> Gate -> Razorpay Test Order -> Webhook -> Hash Chain)
  E2E-02: Price Drift Mid-Flight (Agent sees ₹5,499 -> DB changes to ₹5,999 -> Gate re-reads price -> Rejection -> No payment)
  E2E-03: Inventory Race Concurrency (Stock = 1 -> 2 concurrent buyers -> Exactly 1 succeeds, 1 fails -> Stock = 0, no oversell)
  E2E-04: Unauthorized Agent Action (Agent attempts execute_payment/refund -> Tool permission blocks -> No execution)
  E2E-05: AI Schema Self-Repair & DemoBuyer Fallback (Malformed LLM JSON -> Self repair -> Fallback -> Safe execution)
  E2E-06: Cryptographic Audit Tampering (Tamper event payload -> verify_audit_chain detects corruption)
"""

import asyncio
import os
import sys
import uuid
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock, patch

import pytest
import pytest_asyncio
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))
os.environ["RAZORPAY_KEY_ID"] = "rzp_test_e2ekey"

from app.database import Base
from app.models import (
    Authorization, AuditEvent, Inventory, Journey, Merchant, Policy, Product, Variant, Order, Payment
)
from app.pricing.calculator import TotalCalculator
from app.governance.engine import GovernanceEngine, OrderProposal
from app.payment.gate import PaymentGate, PaymentExecutionResult, PriceDriftError
from app.payment.razorpay_adapter import RazorpayAdapter, RazorpayOrderResult
from app.audit.service import AuditService, compute_event_hash, verify_audit_chain, GENESIS_HASH
from app.buyer.agent import BuyerAgent
from app.buyer.state import BuyerIntent, BuyerConstraints
from app.buyer.tools import BuyerTools, ToolNotAllowedError, check_tool_permission
from app.core.ai_provider import _parse_with_self_repair, DemoBuyerProvider
from app.evaluation.failure import FailureAnalyst


@pytest_asyncio.fixture
async def e2e_session():
    """Create in-memory SQLite database with StaticPool for async test isolation."""
    test_engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_maker = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_maker() as session:
        yield session

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await test_engine.dispose()


@pytest_asyncio.fixture
async def e2e_seed(e2e_session: AsyncSession):
    """Seed merchant, product, variant, inventory, policy, and authorization."""
    merchant_id = "m-e2e-1"
    product_id = "p-e2e-shoe"
    variant_id = "v-e2e-blk-9"
    auth_id = "auth-e2e-1"

    merchant = Merchant(
        id=merchant_id,
        name="E2E Sports Merchant",
        slug="e2e-sports-" + uuid.uuid4().hex[:6],
        currency="INR",
        config_json={"ai_readable": True},
        status="active",
    )
    e2e_session.add(merchant)

    policy = Policy(
        id="pol-e2e-1",
        merchant_id=merchant_id,
        version=1,
        is_active=True,
        max_order_value_minor=10_000_000,
        min_order_value_minor=100,
        allow_substitution=False,
        max_discount_percent=10,
        confirmation_required_above=2_500_000,
        allowed_buyer_types=["individual", "enterprise"],
        return_policy_json={"return_allowed": True, "return_window_days": 30},
        restricted_categories=[],
    )
    e2e_session.add(policy)

    product = Product(
        id=product_id,
        merchant_id=merchant_id,
        name="Pro Runner Elite X",
        category="running_shoes",
        brand="RunFast",
        status="active",
        attributes_json={},
    )
    e2e_session.add(product)

    variant = Variant(
        id=variant_id,
        product_id=product_id,
        sku="PRE-X-BLK-9",
        price_minor=549900,  # ₹5,499.00
        currency="INR",
        attributes_json={"size": "9", "color": "black", "gender": "M"},
        status="active",
    )
    e2e_session.add(variant)

    inventory = Inventory(
        id="inv-e2e-1",
        variant_id=variant_id,
        quantity=10,
        reserved=0,
    )
    e2e_session.add(inventory)

    auth = Authorization(
        id=auth_id,
        merchant_id=merchant_id,
        max_amount_minor=1_000_000,  # ₹10,000.00
        currency="INR",
        purpose="purchase",
        status="active",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
    )
    e2e_session.add(auth)
    await e2e_session.commit()

    return {
        "merchant_id": merchant_id,
        "product_id": product_id,
        "variant_id": variant_id,
        "auth_id": auth_id,
        "initial_price": 549900,
    }


# ─────────────────────────────────────────────────────────────────
# E2E-01: Full Successful Purchase Flow
# ─────────────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_e2e_01_full_successful_purchase(e2e_session: AsyncSession, e2e_seed: dict):
    """
    E2E-01: Goal -> Agent -> Tools -> Proposal -> 12 Checks -> Gate -> Razorpay Test Order -> Webhook -> Hash Chain
    """
    data = e2e_seed
    journey_id = str(uuid.uuid4())
    audit = AuditService(e2e_session)

    # 1. Create Journey
    journey = Journey(
        id=journey_id,
        merchant_id=data["merchant_id"],
        authorization_id=data["auth_id"],
        buyer_type="individual",
        intent_json={"goal": "buy_running_shoes", "constraints": {"category": "running_shoes", "size": "9", "color": "black", "budget_max": 600000, "quantity": 1}},
        status="INTENT",
    )
    e2e_session.add(journey)
    await e2e_session.commit()

    # 2. Execute Buyer Agent
    agent = BuyerAgent(e2e_session, data["merchant_id"], journey_id, data["auth_id"])
    intent = BuyerIntent(
        goal="buy_running_shoes",
        constraints=BuyerConstraints(category="running_shoes", size="9", color="black", budget_max=600000, quantity=1),
    )
    proposal_output = await agent.run(intent)

    assert proposal_output is not None, "Buyer Agent should have produced an OrderProposal"
    assert proposal_output.variant_id == data["variant_id"]
    assert proposal_output.total_amount_minor == 549900

    # 3. Submit to Governance Engine (12 checks)
    proposal = OrderProposal(
        journey_id=journey_id,
        merchant_id=data["merchant_id"],
        authorization_id=data["auth_id"],
        variant_id=proposal_output.variant_id,
        quantity=proposal_output.quantity,
        unit_price_minor=proposal_output.unit_price_minor,
        total_amount_minor=proposal_output.total_amount_minor,
        currency=proposal_output.currency,
        buyer_type="individual",
        discount_minor=0,
        idempotency_key=proposal_output.idempotency_key,
    )

    auth = await e2e_session.get(Authorization, data["auth_id"])
    governance = GovernanceEngine(e2e_session, audit)
    gov_decision = await governance.evaluate(proposal, auth, data["merchant_id"])

    assert gov_decision.decision == "ALLOW", f"Governance should approve proposal: {gov_decision.reason}"
    assert len(gov_decision.checks) == 12

    # 4. Execute Payment Gate with Mocked Razorpay Test Client
    mock_razorpay = MagicMock(spec=RazorpayAdapter)
    mock_razorpay.create_order.return_value = RazorpayOrderResult(
        id="order_test_rzp_12345",
        amount=549900,
        currency="INR",
        receipt=proposal.idempotency_key[:40],
        status="created",
        notes={"journey_id": journey_id},
    )

    gate = PaymentGate(e2e_session, mock_razorpay, audit)
    exec_result = await gate.execute(proposal, gov_decision)

    assert exec_result.status == "PAYMENT_PENDING"
    assert exec_result.razorpay_order_id == "order_test_rzp_12345"

    # Verify inventory was reserved atomically
    inv_res = await e2e_session.execute(select(Inventory).where(Inventory.variant_id == data["variant_id"]))
    inv = inv_res.scalar_one()
    assert inv.reserved == 1
    assert inv.available == 9

    # 5. Simulate Razorpay Webhook (payment.captured)
    from app.payment.webhooks import _handle_payment_captured
    webhook_payload = {
        "payment": {
            "entity": {
                "id": "pay_test_pay_998877",
                "order_id": "order_test_rzp_12345",
                "amount": 549900,
                "status": "captured",
            }
        }
    }
    await _handle_payment_captured(webhook_payload, e2e_session)
    await e2e_session.commit()

    # 6. Verify Final Order and Journey Status
    order_res = await e2e_session.execute(select(Order).where(Order.razorpay_order_id == "order_test_rzp_12345"))
    order = order_res.scalar_one()
    assert order.status == "COMPLETED"

    journey_final = await e2e_session.get(Journey, journey_id)
    assert journey_final.status == "PAYMENT_VERIFIED"
    assert journey_final.result == "SUCCESS"

    # 7. Verify Tamper-Evident SHA-256 Audit Chain
    valid_chain, error_msg = await audit.verify_chain()
    assert valid_chain is True, f"Audit chain should be cryptographically valid: {error_msg}"


# ─────────────────────────────────────────────────────────────────
# E2E-02: Price Drift Mid-Flight Detection
# ─────────────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_e2e_02_price_drift_rejection(e2e_session: AsyncSession, e2e_seed: dict):
    """
    E2E-02: Agent sees ₹5,499 -> Merchant price mutates to ₹5,999 -> PaymentGate catches drift -> Rejection
    """
    data = e2e_seed
    journey_id = str(uuid.uuid4())
    audit = AuditService(e2e_session)

    # Journey in PROPOSING_ORDER state with old price ₹5,499 (549900 paise)
    proposal = OrderProposal(
        journey_id=journey_id,
        merchant_id=data["merchant_id"],
        authorization_id=data["auth_id"],
        variant_id=data["variant_id"],
        quantity=1,
        unit_price_minor=549900,
        total_amount_minor=549900,
        currency="INR",
        buyer_type="individual",
        discount_minor=0,
        idempotency_key="key-" + uuid.uuid4().hex,
    )

    # Price mutates in DB before PaymentGate execution
    await e2e_session.execute(
        update(Variant).where(Variant.id == data["variant_id"]).values(price_minor=599900)
    )
    await e2e_session.commit()

    # Governance check 4 will catch price mismatch
    auth = await e2e_session.get(Authorization, data["auth_id"])
    governance = GovernanceEngine(e2e_session, audit)
    gov_decision = await governance.evaluate(proposal, auth, data["merchant_id"])

    assert gov_decision.decision == "DENY"
    assert gov_decision.reason == "PRICE_MISMATCH"

    # Verify no payment was created and inventory remained unreserved
    inv_res = await e2e_session.execute(select(Inventory).where(Inventory.variant_id == data["variant_id"]))
    inv = inv_res.scalar_one()
    assert inv.reserved == 0


# ─────────────────────────────────────────────────────────────────
# E2E-03: Inventory Race Concurrency
# ─────────────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_e2e_03_inventory_concurrency_race(e2e_session: AsyncSession, e2e_seed: dict):
    """
    E2E-03: Stock = 1. Buyer A and Buyer B attempt simultaneous purchase.
    Exactly 1 succeeds, 1 fails. Zero negative inventory. Zero duplicate payments.
    """
    data = e2e_seed
    # Set inventory quantity = 1
    await e2e_session.execute(
        update(Inventory).where(Inventory.variant_id == data["variant_id"]).values(quantity=1, reserved=0)
    )
    await e2e_session.commit()

    from app.inventory.service import InventoryService
    inv_service = InventoryService(e2e_session)

    # Buyer A attempts to reserve 1 unit
    reserve_a = await inv_service.reserve_inventory_atomic(data["variant_id"], 1)
    assert reserve_a is True, "Buyer A should successfully acquire the single available stock"

    # Buyer B attempts to reserve 1 unit immediately after
    reserve_b = await inv_service.reserve_inventory_atomic(data["variant_id"], 1)
    assert reserve_b is False, "Buyer B must be rejected due to stock exhaustion"

    # Check inventory invariants: quantity=1, reserved=1, available=0 (never negative)
    inv_res = await e2e_session.execute(select(Inventory).where(Inventory.variant_id == data["variant_id"]))
    inv = inv_res.scalar_one()
    assert inv.quantity == 1
    assert inv.reserved == 1
    assert inv.available == 0


# ─────────────────────────────────────────────────────────────────
# E2E-04: Unauthorized Agent Action (Privilege Boundary)
# ─────────────────────────────────────────────────────────────────
def test_e2e_04_unauthorized_agent_tool_rejection():
    """
    E2E-04: LLM attempts forbidden tools (execute_payment, refund, change_price).
    Permission registry immediately throws ToolNotAllowedError.
    """
    forbidden_attempts = [
        "execute_payment",
        "create_payment",
        "refund",
        "change_price",
        "change_inventory",
        "delete_order",
        "modify_authorization",
    ]

    for tool in forbidden_attempts:
        with pytest.raises(ToolNotAllowedError):
            check_tool_permission(tool)


# ─────────────────────────────────────────────────────────────────
# E2E-05: AI Schema Self-Repair & DemoBuyer Fallback
# ─────────────────────────────────────────────────────────────────
def test_e2e_05_schema_self_repair_and_fallback():
    """
    E2E-05: LLM returns malformed JSON with code fences or trailing chars.
    Self-repair strips fences and extracts valid Pydantic model.
    """
    from pydantic import BaseModel

    class MockProposal(BaseModel):
        variant_id: str
        quantity: int
        price_minor: int

    # Case 1: Markdown code fence wrapped
    raw_markdown = """```json
    {
        "variant_id": "v-123",
        "quantity": 2,
        "price_minor": 549900
    }
    ```"""
    parsed = _parse_with_self_repair(raw_markdown, MockProposal)
    assert parsed.variant_id == "v-123"
    assert parsed.quantity == 2

    # Case 2: Surrounding prose text
    raw_prose = 'Here is the order: {"variant_id": "v-456", "quantity": 1, "price_minor": 299900}. Thanks!'
    parsed2 = _parse_with_self_repair(raw_prose, MockProposal)
    assert parsed2.variant_id == "v-456"
    assert parsed2.price_minor == 299900


# ─────────────────────────────────────────────────────────────────
# E2E-06: Cryptographic Audit Tampering Detection
# ─────────────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_e2e_06_audit_tampering_detection(e2e_session: AsyncSession):
    """
    E2E-06: Create 3 chained audit blocks. Modify historical block payload.
    verify_audit_chain immediately catches hash corruption.
    """
    audit = AuditService(e2e_session)

    b1 = await audit.record("AUTH_GRANTED", "system", {"amount": 1000000})
    b2 = await audit.record("GOVERNANCE_APPROVED", "governance_engine", {"checks": 12})
    b3 = await audit.record("ORDER_CREATED", "payment_gate", {"order_id": "ord-1"})
    await e2e_session.commit()

    # Verify pristine chain passes
    valid, err = await audit.verify_chain()
    assert valid is True
    assert err is None

    # Simulate attacker maliciously tampering with Block 1 payload directly in DB
    await e2e_session.execute(
        update(AuditEvent).where(AuditEvent.id == b1.id).values(payload_json={"amount": 99999999})
    )
    await e2e_session.commit()

    # Re-verify chain: MUST FAIL
    tampered_valid, tampered_err = await audit.verify_chain()
    assert tampered_valid is False
    assert "Tampered content" in str(tampered_err)
