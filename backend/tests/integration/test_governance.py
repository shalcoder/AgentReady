"""
Integration Tests — Governance Engine + DB
Tests use an isolated async SQLite DB with StaticPool.
Tests the 12-check Governance sequence end-to-end.
"""

import asyncio
import os
import sys
import uuid
from datetime import datetime, timezone, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))
os.environ["RAZORPAY_KEY_ID"] = "rzp_test_testkey"

from app.database import Base
from app.governance.engine import GovernanceEngine, OrderProposal
from app.models import (
    Authorization, Inventory, Journey, Merchant, Policy, Product, Variant, Order
)
from app.inventory.service import InventoryService
from app.audit.service import AuditService


@pytest_asyncio.fixture
async def async_session():
    """Create in-memory SQLite database with StaticPool so all connections share the DB."""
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
async def seed_data(async_session: AsyncSession):
    """Seed test data for merchant, policy, product, variant, inventory, auth, journey."""
    merchant_id = "m-test-1"
    variant_id = "v-test-1"
    auth_id = "auth-test-1"
    journey_id = str(uuid.uuid4())

    merchant = Merchant(
        id=merchant_id,
        name="Test Merchant",
        slug="test-merchant-" + uuid.uuid4().hex[:8],
        currency="INR",
        config_json={},
        status="active",
    )
    async_session.add(merchant)

    policy = Policy(
        id="pol-test-1",
        merchant_id=merchant_id,
        version=1,
        is_active=True,
        max_order_value_minor=10_000_000,
        min_order_value_minor=100,
        allow_substitution=False,
        max_discount_percent=10,
        confirmation_required_above=2_500_000,
        allowed_buyer_types=["individual"],
        return_policy_json={"return_allowed": True, "return_window_days": 7},
        restricted_categories=[],
    )
    async_session.add(policy)

    product = Product(
        id="p-test-1",
        merchant_id=merchant_id,
        name="Test Running Shoe",
        category="running_shoes",
        brand="TestBrand",
        status="active",
        attributes_json={},
    )
    async_session.add(product)

    variant = Variant(
        id=variant_id,
        product_id="p-test-1",
        sku="TRS-BLK-9",
        price_minor=549900,
        currency="INR",
        attributes_json={"size": "9", "color": "black"},
        status="active",
    )
    async_session.add(variant)

    inventory = Inventory(
        id="inv-test-1",
        variant_id=variant_id,
        quantity=50,
        reserved=0,
    )
    async_session.add(inventory)

    auth = Authorization(
        id=auth_id,
        merchant_id=merchant_id,
        max_amount_minor=1_000_000,
        currency="INR",
        purpose="purchase",
        status="active",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    async_session.add(auth)

    journey = Journey(
        id=journey_id,
        merchant_id=merchant_id,
        authorization_id=auth_id,
        buyer_type="individual",
        intent_json={"goal": "buy_running_shoes"},
        status="PROPOSING_ORDER",
    )
    async_session.add(journey)
    await async_session.commit()

    return {
        "merchant_id": merchant_id,
        "variant_id": variant_id,
        "auth_id": auth_id,
        "journey_id": journey_id,
    }


@pytest.mark.asyncio
async def test_governance_all_checks_pass(async_session: AsyncSession, seed_data: dict):
    """Happy path — all 12 governance checks must pass."""
    proposal = OrderProposal(
        journey_id=seed_data["journey_id"],
        merchant_id=seed_data["merchant_id"],
        authorization_id=seed_data["auth_id"],
        variant_id=seed_data["variant_id"],
        quantity=1,
        unit_price_minor=549900,
        total_amount_minor=549900,
        currency="INR",
        buyer_type="individual",
        discount_minor=0,
        idempotency_key="key-" + uuid.uuid4().hex,
    )

    auth = await async_session.get(Authorization, seed_data["auth_id"])
    engine = GovernanceEngine(async_session)
    decision = await engine.evaluate(proposal, auth, seed_data["merchant_id"])

    assert decision.decision == "ALLOW", f"Expected ALLOW, got: {decision.reason}"
    assert len(decision.checks) == 12


@pytest.mark.asyncio
async def test_governance_price_mismatch_denied(async_session: AsyncSession, seed_data: dict):
    """Governance Check 4: Price mismatch must return PRICE_MISMATCH."""
    proposal = OrderProposal(
        journey_id=seed_data["journey_id"],
        merchant_id=seed_data["merchant_id"],
        authorization_id=seed_data["auth_id"],
        variant_id=seed_data["variant_id"],
        quantity=1,
        unit_price_minor=299900,  # WRONG price — DB has 549900
        total_amount_minor=299900,
        currency="INR",
        buyer_type="individual",
        discount_minor=0,
        idempotency_key="key-" + uuid.uuid4().hex,
    )

    auth = await async_session.get(Authorization, seed_data["auth_id"])
    engine = GovernanceEngine(async_session)
    decision = await engine.evaluate(proposal, auth, seed_data["merchant_id"])

    assert decision.decision == "DENY"
    assert decision.reason == "PRICE_MISMATCH"


@pytest.mark.asyncio
async def test_governance_inventory_exhausted_denied(async_session: AsyncSession, seed_data: dict):
    """Governance Check 5: Zero inventory must deny."""
    from sqlalchemy import update

    await async_session.execute(
        update(Inventory)
        .where(Inventory.variant_id == seed_data["variant_id"])
        .values(quantity=0, reserved=0)
    )
    await async_session.commit()

    proposal = OrderProposal(
        journey_id=seed_data["journey_id"],
        merchant_id=seed_data["merchant_id"],
        authorization_id=seed_data["auth_id"],
        variant_id=seed_data["variant_id"],
        quantity=1,
        unit_price_minor=549900,
        total_amount_minor=549900,
        currency="INR",
        buyer_type="individual",
        discount_minor=0,
        idempotency_key="key-" + uuid.uuid4().hex,
    )

    auth = await async_session.get(Authorization, seed_data["auth_id"])
    engine = GovernanceEngine(async_session)
    decision = await engine.evaluate(proposal, auth, seed_data["merchant_id"])

    assert decision.decision == "DENY"
    assert decision.reason == "INVENTORY_UNAVAILABLE"


@pytest.mark.asyncio
async def test_governance_amount_exceeds_auth(async_session: AsyncSession, seed_data: dict):
    """Governance Check 9: Amount exceeding authorization must deny."""
    proposal = OrderProposal(
        journey_id=seed_data["journey_id"],
        merchant_id=seed_data["merchant_id"],
        authorization_id=seed_data["auth_id"],
        variant_id=seed_data["variant_id"],
        quantity=20,  # 20 × 549900 = 10,998,000 > 1,000,000 auth limit
        unit_price_minor=549900,
        total_amount_minor=10_998_000,
        currency="INR",
        buyer_type="individual",
        discount_minor=0,
        idempotency_key="key-" + uuid.uuid4().hex,
    )

    auth = await async_session.get(Authorization, seed_data["auth_id"])
    engine = GovernanceEngine(async_session)
    decision = await engine.evaluate(proposal, auth, seed_data["merchant_id"])

    assert decision.decision == "DENY"
    assert decision.reason == "AMOUNT_EXCEEDS_AUTHORIZATION"


@pytest.mark.asyncio
async def test_inventory_atomic_reserve(async_session: AsyncSession, seed_data: dict):
    """Test that inventory reservation is atomic and available stock decreases."""
    service = InventoryService(async_session)
    available_before = await service.get_available(seed_data["variant_id"])
    assert available_before > 0

    success = await service.reserve_inventory_atomic(seed_data["variant_id"], 5)
    assert success is True

    available_after = await service.get_available(seed_data["variant_id"])
    assert available_after == available_before - 5


@pytest.mark.asyncio
async def test_inventory_insufficient_stock_fails(async_session: AsyncSession, seed_data: dict):
    """Test that reservation fails when requested quantity exceeds available."""
    service = InventoryService(async_session)
    success = await service.reserve_inventory_atomic(seed_data["variant_id"], 1_000_000)
    assert success is False


@pytest.mark.asyncio
async def test_audit_chain_integrity(async_session: AsyncSession, seed_data: dict):
    """Test that audit chain records and verifies correctly."""
    audit = AuditService(async_session)

    e1 = await audit.record("TEST_EVT_1", "test", {"step": 1})
    e2 = await audit.record("TEST_EVT_2", "test", {"step": 2})
    e3 = await audit.record("TEST_EVT_3", "test", {"step": 3})

    assert e2.previous_hash == e1.event_hash
    assert e3.previous_hash == e2.event_hash

    valid, err = await audit.verify_chain()
    assert valid is True, f"Chain should be valid but got error: {err}"


@pytest.mark.asyncio
async def test_idempotent_governance_return(async_session: AsyncSession, seed_data: dict):
    """Test that duplicate idempotency key returns IDEMPOTENT_RETURN."""
    idem_key = "idem-test-key-" + uuid.uuid4().hex

    existing_order = Order(
        journey_id=seed_data["journey_id"],
        variant_id=seed_data["variant_id"],
        quantity=1,
        unit_price_minor=549900,
        total_amount_minor=549900,
        currency="INR",
        idempotency_key=idem_key,
        status="PAYMENT_PENDING",
    )
    async_session.add(existing_order)
    await async_session.flush()

    proposal = OrderProposal(
        journey_id=seed_data["journey_id"],
        merchant_id=seed_data["merchant_id"],
        authorization_id=seed_data["auth_id"],
        variant_id=seed_data["variant_id"],
        quantity=1,
        unit_price_minor=549900,
        total_amount_minor=549900,
        currency="INR",
        buyer_type="individual",
        discount_minor=0,
        idempotency_key=idem_key,  # Same key
    )

    auth = await async_session.get(Authorization, seed_data["auth_id"])
    engine = GovernanceEngine(async_session)
    decision = await engine.evaluate(proposal, auth, seed_data["merchant_id"])

    assert decision.reason == "IDEMPOTENT_RETURN"
    assert decision.existing_order_id == existing_order.id
