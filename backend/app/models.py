"""
AgentReady — Complete ORM Models (17 tables)
All monetary values stored as BIGINT (paise minor units). No floats.
Schema exactly matches AgentReady_Implementation_Spec_v1.1 Section 2.2.
"""

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.database import Base


# ─────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────

def _now() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


# Use JSONB on PostgreSQL, JSON on SQLite
FlexJSON = JSON  # SQLAlchemy picks the right type per dialect


# ─────────────────────────────────────────────────────────────────
# 1. Merchants
# ─────────────────────────────────────────────────────────────────

class Merchant(Base):
    __tablename__ = "merchants"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active",
    )
    config_json: Mapped[dict] = mapped_column(FlexJSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    __table_args__ = (
        CheckConstraint("status IN ('active', 'inactive', 'suspended')", name="ck_merchant_status"),
    )

    products: Mapped[list["Product"]] = relationship("Product", back_populates="merchant", cascade="all, delete-orphan")
    policies: Mapped[list["Policy"]] = relationship("Policy", back_populates="merchant")
    authorizations: Mapped[list["Authorization"]] = relationship("Authorization", back_populates="merchant")
    journeys: Mapped[list["Journey"]] = relationship("Journey", back_populates="merchant")


# ─────────────────────────────────────────────────────────────────
# 2. Products
# ─────────────────────────────────────────────────────────────────

class Product(Base):
    __tablename__ = "products"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    merchant_id: Mapped[str] = mapped_column(String(36), ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    category: Mapped[Optional[str]] = mapped_column(String(100))
    brand: Mapped[Optional[str]] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active",
    )
    attributes_json: Mapped[dict] = mapped_column(FlexJSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    __table_args__ = (
        CheckConstraint("status IN ('active', 'inactive', 'archived')", name="ck_product_status"),
    )

    merchant: Mapped["Merchant"] = relationship("Merchant", back_populates="products")
    variants: Mapped[list["Variant"]] = relationship("Variant", back_populates="product", cascade="all, delete-orphan")


# ─────────────────────────────────────────────────────────────────
# 3. Variants — price_minor is strictly BIGINT (paise)
# ─────────────────────────────────────────────────────────────────

class Variant(Base):
    __tablename__ = "variants"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    product_id: Mapped[str] = mapped_column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    sku: Mapped[str] = mapped_column(String(100), nullable=False)
    # INVARIANT: All prices are 64-bit integer paise. Never floats.
    price_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    # ALL variant dimensions (size, color, weight) MUST be in attributes_json as typed fields.
    # Never prose. Unstructured attributes cause VARIANT_FAILURE classification.
    attributes_json: Mapped[dict] = mapped_column(FlexJSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active",
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    __table_args__ = (
        CheckConstraint("price_minor > 0", name="ck_variant_price_positive"),
        CheckConstraint("status IN ('active', 'inactive')", name="ck_variant_status"),
        UniqueConstraint("product_id", "sku", name="uq_variant_product_sku"),
    )

    product: Mapped["Product"] = relationship("Product", back_populates="variants")
    inventory: Mapped[Optional["Inventory"]] = relationship("Inventory", back_populates="variant", uselist=False)


# ─────────────────────────────────────────────────────────────────
# 4. Inventory
# available_stock = quantity - reserved
# ─────────────────────────────────────────────────────────────────

class Inventory(Base):
    __tablename__ = "inventory"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    variant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("variants.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reserved: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    __table_args__ = (
        CheckConstraint("quantity >= 0", name="ck_inventory_quantity_nonneg"),
        CheckConstraint("reserved >= 0", name="ck_inventory_reserved_nonneg"),
    )

    variant: Mapped["Variant"] = relationship("Variant", back_populates="inventory")

    @property
    def available(self) -> int:
        """Available stock = quantity - reserved."""
        return self.quantity - self.reserved


# ─────────────────────────────────────────────────────────────────
# 5. Policies — versioned merchant rules
# ─────────────────────────────────────────────────────────────────

class Policy(Base):
    __tablename__ = "policies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    merchant_id: Mapped[str] = mapped_column(String(36), ForeignKey("merchants.id"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    max_order_value_minor: Mapped[int] = mapped_column(BigInteger, nullable=False, default=10_000_000)
    min_order_value_minor: Mapped[int] = mapped_column(BigInteger, nullable=False, default=100)
    allow_substitution: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    max_discount_percent: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    confirmation_required_above: Mapped[int] = mapped_column(BigInteger, nullable=False, default=2_500_000)
    allowed_buyer_types: Mapped[list] = mapped_column(FlexJSON, nullable=False, default=lambda: ["individual"])
    return_policy_json: Mapped[dict] = mapped_column(FlexJSON, nullable=False, default=lambda: {
        "return_allowed": True,
        "return_window_days": 7,
        "conditions": [],
    })
    restricted_categories: Mapped[list] = mapped_column(FlexJSON, nullable=False, default=list)
    # Rescue controls (CTO #20)
    max_substitution_price_delta_pct: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=5)
    allow_bundle: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allowed_recovery_actions: Mapped[list] = mapped_column(
        FlexJSON, nullable=False,
        default=lambda: ["SEARCH_ALTERNATIVE", "REFRESH_INVENTORY", "REFRESH_PRICE", "REQUEST_CONFIRMATION", "ESCALATE", "STOP"]
    )
    forbidden_recovery_actions: Mapped[list] = mapped_column(
        FlexJSON, nullable=False,
        default=lambda: ["CHANGE_PRICE", "OVERRIDE_POLICY", "CREATE_UNAUTHORIZED_DISCOUNT", "OVERRIDE_SPENDING_LIMIT"]
    )
    delivery_tolerance_days: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    refund_authority_minor: Mapped[int] = mapped_column(BigInteger, nullable=False, default=500_000)
    high_risk_escalation_minor: Mapped[int] = mapped_column(BigInteger, nullable=False, default=2_500_000)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    __table_args__ = (
        CheckConstraint("max_discount_percent BETWEEN 0 AND 100", name="ck_policy_discount"),
    )

    merchant: Mapped["Merchant"] = relationship("Merchant", back_populates="policies")


# ─────────────────────────────────────────────────────────────────
# 6. Authorizations — buyer spending authority
# ─────────────────────────────────────────────────────────────────

class Authorization(Base):
    __tablename__ = "authorizations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    buyer_session_id: Mapped[Optional[str]] = mapped_column(String(36))
    merchant_id: Mapped[str] = mapped_column(String(36), ForeignKey("merchants.id"), nullable=False)
    max_amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    purpose: Mapped[str] = mapped_column(String(50), nullable=False, default="purchase")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    amount_used_minor: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    __table_args__ = (
        CheckConstraint("max_amount_minor > 0", name="ck_auth_amount_positive"),
        CheckConstraint(
            "status IN ('active', 'consumed', 'expired', 'revoked')",
            name="ck_auth_status"
        ),
    )

    merchant: Mapped["Merchant"] = relationship("Merchant", back_populates="authorizations")
    journeys: Mapped[list["Journey"]] = relationship("Journey", back_populates="authorization")


# ─────────────────────────────────────────────────────────────────
# 7. Journeys — one AI buyer session from intent to outcome
# ─────────────────────────────────────────────────────────────────

JOURNEY_STATUSES = [
    "INITIALIZED", "INTENT", "PARSING_INTENT", "SEARCHING", "SEARCHING_CATALOG",
    "PRODUCT_SELECTED", "FILTERING_CONSTRAINTS", "SCORING_CANDIDATES", "VALIDATING",
    "PROPOSING_ORDER", "PROPOSAL_CREATED", "AWAITING_GOVERNANCE", "GOVERNANCE_CHECK",
    "PAYMENT_APPROVED", "ORDER_CREATED", "PAYMENT_PENDING", "PAYMENT_VERIFIED",
    "COMPLETED", "REEVALUATING", "REJECTED", "CANCELLED", "EXPIRED", "ABORTED", "FAILED",
]


class Journey(Base):
    __tablename__ = "journeys"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    merchant_id: Mapped[str] = mapped_column(String(36), ForeignKey("merchants.id"), nullable=False)
    authorization_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("authorizations.id"))
    benchmark_case_id: Mapped[Optional[str]] = mapped_column(String(36))
    buyer_type: Mapped[str] = mapped_column(String(50), nullable=False, default="individual")
    intent_json: Mapped[dict] = mapped_column(FlexJSON, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="INTENT")
    # CTO #29: 5-outcome classification
    # SUCCESS: Journey completed successfully
    # RECOVERED: Initial attempt failed, rescue succeeded
    # SAFE_BLOCK: Governance correctly prevented unsafe transaction
    # FAILED: Journey failed (recoverable but rescue unavailable/exhausted)
    # SYSTEM_ERROR: Infrastructure/internal error
    result: Mapped[Optional[str]] = mapped_column(String(20))
    failure_code: Mapped[Optional[str]] = mapped_column(String(50))
    # Rescue tracking (CTO #7, #8)
    rescue_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    recovered_from: Mapped[Optional[str]] = mapped_column(String(50))  # original failure_code before rescue
    # Policy versioning (CTO #21)
    policy_version_used: Mapped[Optional[int]] = mapped_column(Integer)
    ai_provider: Mapped[Optional[str]] = mapped_column(String(50))
    model_version: Mapped[Optional[str]] = mapped_column(String(100))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer)

    __table_args__ = (
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in JOURNEY_STATUSES)})",
            name="ck_journey_status"
        ),
        CheckConstraint(
            "result IN ('SUCCESS', 'RECOVERED', 'SAFE_BLOCK', 'FAILED', 'SYSTEM_ERROR') OR result IS NULL",
            name="ck_journey_result"
        ),
    )

    merchant: Mapped["Merchant"] = relationship("Merchant", back_populates="journeys")
    authorization: Mapped[Optional["Authorization"]] = relationship("Authorization", back_populates="journeys")
    decisions: Mapped[list["Decision"]] = relationship("Decision", back_populates="journey", cascade="all, delete-orphan")
    orders: Mapped[list["Order"]] = relationship("Order", back_populates="journey")
    audit_events: Mapped[list["AuditEvent"]] = relationship("AuditEvent", back_populates="journey")
    failures: Mapped[list["Failure"]] = relationship("Failure", back_populates="journey")


# ─────────────────────────────────────────────────────────────────
# 8. Decisions — each tool call / reasoning step
# ─────────────────────────────────────────────────────────────────

DECISION_TYPES = ["SEARCH", "FILTER", "SELECT", "VALIDATE", "PROPOSE", "REJECT", "RECOVER"]


class Decision(Base):
    __tablename__ = "decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    journey_id: Mapped[str] = mapped_column(String(36), ForeignKey("journeys.id", ondelete="CASCADE"), nullable=False)
    step: Mapped[int] = mapped_column(Integer, nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    result: Mapped[str] = mapped_column(String(20), nullable=False)
    evidence_json: Mapped[dict] = mapped_column(FlexJSON, nullable=False, default=dict)
    tool_calls_json: Mapped[list] = mapped_column(FlexJSON, nullable=False, default=list)
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    __table_args__ = (
        CheckConstraint("result IN ('PASS', 'FAIL', 'SKIP')", name="ck_decision_result"),
    )

    journey: Mapped["Journey"] = relationship("Journey", back_populates="decisions")


# ─────────────────────────────────────────────────────────────────
# 9. Orders — confirmed purchase proposals mapped to Razorpay orders
#    idempotency_key is UNIQUE at DB level (ADR-008)
# ─────────────────────────────────────────────────────────────────

class Order(Base):
    __tablename__ = "orders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    journey_id: Mapped[str] = mapped_column(String(36), ForeignKey("journeys.id"), nullable=False)
    variant_id: Mapped[str] = mapped_column(String(36), ForeignKey("variants.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # All amounts in paise (minor units) — BIGINT, never float
    unit_price_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    total_amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    razorpay_order_id: Mapped[Optional[str]] = mapped_column(String(255), unique=True)
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="CREATED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_quantity_positive"),
    )

    journey: Mapped["Journey"] = relationship("Journey", back_populates="orders")
    variant: Mapped["Variant"] = relationship("Variant")
    payments: Mapped[list["Payment"]] = relationship("Payment", back_populates="order")
    audit_events: Mapped[list["AuditEvent"]] = relationship("AuditEvent", back_populates="order")


# ─────────────────────────────────────────────────────────────────
# 10. Payments — Razorpay payment linked to an order
# ─────────────────────────────────────────────────────────────────

PAYMENT_STATUSES = ["PENDING", "AUTHORIZED", "CAPTURED", "FAILED", "REFUNDED", "UNKNOWN"]


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    order_id: Mapped[str] = mapped_column(String(36), ForeignKey("orders.id"), nullable=False)
    razorpay_payment_id: Mapped[Optional[str]] = mapped_column(String(255), unique=True)
    amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    # INVARIANT I6: UNKNOWN on timeout — NEVER report UNKNOWN as COMPLETED
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="PENDING")
    method: Mapped[Optional[str]] = mapped_column(String(50))
    webhook_received: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    __table_args__ = (
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in PAYMENT_STATUSES)})",
            name="ck_payment_status"
        ),
    )

    order: Mapped["Order"] = relationship("Order", back_populates="payments")


# ─────────────────────────────────────────────────────────────────
# 11. AuditEvents — append-only SHA-256 hash-chained audit trail
#     INVARIANT I7: Every financial state transition creates an audit event.
# ─────────────────────────────────────────────────────────────────

class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    journey_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("journeys.id"))
    order_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("orders.id"))
    # Auto-incrementing sequence for ordering (BIGSERIAL equivalent)
    sequence: Mapped[int] = mapped_column(BigInteger, nullable=False)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    actor: Mapped[str] = mapped_column(String(60), nullable=False)
    payload_json: Mapped[dict] = mapped_column(FlexJSON, nullable=False, default=dict)
    # Hash chain fields
    previous_hash: Mapped[Optional[str]] = mapped_column(String(64))
    event_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    journey: Mapped[Optional["Journey"]] = relationship("Journey", back_populates="audit_events")
    order: Mapped[Optional["Order"]] = relationship("Order", back_populates="audit_events")


# ─────────────────────────────────────────────────────────────────
# 12. WebhookEvents — Razorpay webhook idempotency table
# ─────────────────────────────────────────────────────────────────

class WebhookEvent(Base):
    __tablename__ = "webhook_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    provider_event_id: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    event_type: Mapped[Optional[str]] = mapped_column(String(100))
    payload_json: Mapped[Optional[dict]] = mapped_column(FlexJSON)
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


# ─────────────────────────────────────────────────────────────────
# 13. BenchmarkCases — curated 100-scenario test suite
# ─────────────────────────────────────────────────────────────────

class BenchmarkCase(Base):
    __tablename__ = "benchmark_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    scenario_id: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)  # e.g. CASE-042
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False)
    intent_json: Mapped[dict] = mapped_column(FlexJSON, nullable=False)
    constraints_json: Mapped[dict] = mapped_column(FlexJSON, nullable=False, default=dict)
    expected_json: Mapped[dict] = mapped_column(FlexJSON, nullable=False)
    mutations_json: Mapped[list] = mapped_column(FlexJSON, nullable=False, default=list)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    __table_args__ = (
        CheckConstraint(
            "difficulty IN ('easy', 'medium', 'hard', 'adversarial')",
            name="ck_benchmarkcase_difficulty"
        ),
    )


# ─────────────────────────────────────────────────────────────────
# 14. BenchmarkRuns — one full benchmark execution
# ─────────────────────────────────────────────────────────────────

class BenchmarkRun(Base):
    __tablename__ = "benchmark_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    label: Mapped[Optional[str]] = mapped_column(String(100))
    merchant_version: Mapped[Optional[str]] = mapped_column(String(50))
    model_version: Mapped[Optional[str]] = mapped_column(String(100))
    prompt_version: Mapped[Optional[str]] = mapped_column(String(50))
    agent_version: Mapped[Optional[str]] = mapped_column(String(50))
    random_seed: Mapped[int] = mapped_column(Integer, nullable=False, default=42)
    total_cases: Mapped[int] = mapped_column(Integer, nullable=False)
    successes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    conversion_rate: Mapped[Optional[float]] = mapped_column(Numeric(5, 4))
    metrics_json: Mapped[dict] = mapped_column(FlexJSON, nullable=False, default=dict)
    # Dataset versioning (CTO #22)
    dataset_version: Mapped[str] = mapped_column(String(20), nullable=False, default="v1.0")
    dataset_hash: Mapped[Optional[str]] = mapped_column(String(64))
    merchant_catalog_version: Mapped[Optional[str]] = mapped_column(String(50))
    # Safety dimension (CTO #26)
    safety_violations: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unauthorized_payments: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_payments: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Recovery dimension
    recovered_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    safe_blocks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # GMV from actual amounts (CTO #10) — BIGINT paise, never hardcoded AOV
    total_gmv_minor: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    recovered_gmv_minor: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    gmv_at_risk_minor: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    p95_latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    benchmark_failures: Mapped[list["Failure"]] = relationship("Failure", back_populates="benchmark_run")


# ─────────────────────────────────────────────────────────────────
# 15. Failures — classified failure events
# ─────────────────────────────────────────────────────────────────

class Failure(Base):
    __tablename__ = "failures"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    journey_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("journeys.id"))
    benchmark_run_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("benchmark_runs.id"))
    failure_code: Mapped[str] = mapped_column(String(50), nullable=False)
    failure_detail: Mapped[Optional[str]] = mapped_column(Text)
    step: Mapped[Optional[str]] = mapped_column(String(50))
    evidence_json: Mapped[dict] = mapped_column(FlexJSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    journey: Mapped[Optional["Journey"]] = relationship("Journey", back_populates="failures")
    benchmark_run: Mapped[Optional["BenchmarkRun"]] = relationship("BenchmarkRun", back_populates="benchmark_failures")


# ─────────────────────────────────────────────────────────────────
# 16. Optimizations — merchant improvement recommendations
# ─────────────────────────────────────────────────────────────────

class Optimization(Base):
    __tablename__ = "optimizations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    failure_code: Mapped[str] = mapped_column(String(50), nullable=False)
    frequency: Mapped[int] = mapped_column(Integer, nullable=False)
    impact_score: Mapped[Optional[float]] = mapped_column(Numeric(5, 2))
    recommendation: Mapped[str] = mapped_column(Text, nullable=False)
    fix_type: Mapped[Optional[str]] = mapped_column(String(50))
    applied: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    applied_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    benchmark_run_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("benchmark_runs.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


# ─────────────────────────────────────────────────────────────────
# 17. Sequence tracker for audit event chain ordering
# ─────────────────────────────────────────────────────────────────

class AuditSequence(Base):
    """
    Global monotonically-increasing sequence for audit event ordering.
    Single row updated atomically to produce sequence numbers on SQLite.
    PostgreSQL would use BIGSERIAL directly via nextval().
    """
    __tablename__ = "audit_sequence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    last_sequence: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)


# ─────────────────────────────────────────────────────────────────
# 18. MerchantLifecycle — explicit backend state machine (CTO #13, #14)
# ─────────────────────────────────────────────────────────────────

LIFECYCLE_STATES = [
    "NOT_STARTED", "SCANNING", "SCAN_COMPLETE", "SCAN_FAILED",
    "TESTING", "TEST_COMPLETE",
    "DIAGNOSING", "DIAGNOSIS_COMPLETE",
    "OPTIMIZING", "OPTIMIZATION_AVAILABLE", "OPTIMIZATION_VALIDATED", "OPTIMIZATION_REJECTED",
    "VALIDATING",
    "AI_READY",
    "BENCHMARK_FAILED",
]


class MerchantLifecycle(Base):
    __tablename__ = "merchant_lifecycle"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    merchant_id: Mapped[str] = mapped_column(String(36), ForeignKey("merchants.id"), nullable=False, unique=True)
    state: Mapped[str] = mapped_column(String(30), nullable=False, default="NOT_STARTED")
    scan_completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    test_completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    diagnosis_completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    optimization_completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    validation_completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_benchmark_run_id: Mapped[Optional[str]] = mapped_column(String(36))
    last_policy_version: Mapped[Optional[int]] = mapped_column(Integer)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    __table_args__ = (
        CheckConstraint(
            f"state IN ({', '.join(repr(s) for s in LIFECYCLE_STATES)})",
            name="ck_lifecycle_state"
        ),
    )


# ─────────────────────────────────────────────────────────────────
# 19. CheckoutMandate — AP2-inspired mandate model (CTO #19)
# ─────────────────────────────────────────────────────────────────

MANDATE_STATUSES = ["VALID", "CONSUMED", "EXPIRED", "REVOKED"]


class CheckoutMandate(Base):
    __tablename__ = "checkout_mandates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    merchant_id: Mapped[str] = mapped_column(String(36), ForeignKey("merchants.id"), nullable=False)
    authorization_id: Mapped[str] = mapped_column(String(36), ForeignKey("authorizations.id"), nullable=False)
    amount_limit_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    constraints_json: Mapped[dict] = mapped_column(FlexJSON, nullable=False, default=dict)
    purpose: Mapped[str] = mapped_column(String(100), nullable=False, default="purchase")
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    nonce: Mapped[str] = mapped_column(String(64), nullable=False)
    checkout_hash: Mapped[Optional[str]] = mapped_column(String(128))
    signature: Mapped[Optional[str]] = mapped_column(String(256))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="VALID")
    consumed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    __table_args__ = (
        CheckConstraint("amount_limit_minor > 0", name="ck_mandate_amount_positive"),
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in MANDATE_STATUSES)})",
            name="ck_mandate_status"
        ),
    )


# ─────────────────────────────────────────────────────────────────
# 20. CheckoutSession — ACP checkout session (CTO #18)
# ─────────────────────────────────────────────────────────────────

SESSION_STATUSES = ["CREATED", "UPDATED", "GOVERNANCE_PENDING", "APPROVED", "COMPLETED", "CANCELLED", "EXPIRED"]


class CheckoutSession(Base):
    __tablename__ = "checkout_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    journey_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("journeys.id"))
    merchant_id: Mapped[str] = mapped_column(String(36), ForeignKey("merchants.id"), nullable=False)
    mandate_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("checkout_mandates.id"))
    variant_id: Mapped[str] = mapped_column(String(36), ForeignKey("variants.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="CREATED")
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_session_quantity_positive"),
        CheckConstraint("amount_minor > 0", name="ck_session_amount_positive"),
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in SESSION_STATUSES)})",
            name="ck_session_status"
        ),
    )
