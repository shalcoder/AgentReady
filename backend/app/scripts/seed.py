"""
Seed Demo Data — Static merchant data + pre-computed demo BenchmarkRun.

CTO point #1: NO auto-benchmark execution on startup.
CTO point #2: Separated from benchmark execution.

Creates:
  - 1 demo merchant (RunFast Sports) with lifecycle
  - 12 products with 35+ variants + inventory
  - Active merchant policy (version 1, with rescue controls)
  - 100 benchmark case metadata (from all_100_scenarios.json)
  - 1 pre-computed demo BenchmarkRun (static, realistic numbers)
  - Pre-computed demo failures from the benchmark run
  - 5 demo journey records with decisions
  - Demo audit events (so audit trail isn't empty)
  - Lifecycle state: SCAN_COMPLETE

INVARIANT: Idempotent — running twice produces the same state.
All prices are in paise (INR minor units).
"""

import hashlib
import json
import logging
import os
import uuid
from datetime import datetime, timezone, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory
from app.models import (
    AuditEvent, AuditSequence, BenchmarkCase, BenchmarkRun, Decision,
    Failure, Inventory, Journey, Merchant, MerchantLifecycle, Policy,
    Product, Variant,
)

logger = logging.getLogger(__name__)

DEMO_MERCHANT_SLUG = "runfast-sports"
DEMO_MERCHANT_NAME = "RunFast Sports"

# ── Product Catalog (prices in paise) ─────────────────────────────

PRODUCTS_SEED = [
    {
        "name": "Pro Runner Elite X",
        "category": "running_shoes",
        "brand": "RunFast",
        "description": "High-performance running shoe for serious athletes",
        "variants": [
            {"sku": "PRE-X-BLK-8", "price_minor": 549900, "attrs": {"size": "8", "color": "black", "gender": "M", "material": "mesh"}},
            {"sku": "PRE-X-BLK-9", "price_minor": 549900, "attrs": {"size": "9", "color": "black", "gender": "M", "material": "mesh"}},
            {"sku": "PRE-X-WHT-8", "price_minor": 549900, "attrs": {"size": "8", "color": "white", "gender": "M", "material": "mesh"}},
            {"sku": "PRE-X-BLK-10","price_minor": 549900, "attrs": {"size": "10","color": "black", "gender": "M", "material": "mesh"}},
        ],
    },
    {
        "name": "Pro Runner Elite X Women's",
        "category": "running_shoes",
        "brand": "RunFast",
        "description": "High-performance running shoe, women's fit",
        "variants": [
            {"sku": "PRE-XW-PNK-6", "price_minor": 499900, "attrs": {"size": "6", "color": "pink", "gender": "F", "material": "mesh"}},
            {"sku": "PRE-XW-PNK-7", "price_minor": 499900, "attrs": {"size": "7", "color": "pink", "gender": "F", "material": "mesh"}},
            {"sku": "PRE-XW-BLU-6", "price_minor": 499900, "attrs": {"size": "6", "color": "blue", "gender": "F", "material": "mesh"}},
        ],
    },
    {
        "name": "TrailBlaze Enduro",
        "category": "trail_shoes",
        "brand": "RunFast",
        "description": "Off-road trail running shoe with aggressive grip",
        "variants": [
            {"sku": "TBE-GRN-9",  "price_minor": 699900, "attrs": {"size": "9",  "color": "green", "gender": "M", "material": "rubber_outsole"}},
            {"sku": "TBE-GRN-10", "price_minor": 699900, "attrs": {"size": "10", "color": "green", "gender": "M", "material": "rubber_outsole"}},
            {"sku": "TBE-GRY-9",  "price_minor": 699900, "attrs": {"size": "9",  "color": "grey",  "gender": "M", "material": "rubber_outsole"}},
        ],
    },
    {
        "name": "SpeedMax Training Shoe",
        "category": "training_shoes",
        "brand": "RunFast",
        "description": "Versatile training shoe for gym and outdoor workouts",
        "variants": [
            {"sku": "SMT-BLK-7",  "price_minor": 299900, "attrs": {"size": "7",  "color": "black", "gender": "U", "material": "synthetic"}},
            {"sku": "SMT-BLK-8",  "price_minor": 299900, "attrs": {"size": "8",  "color": "black", "gender": "U", "material": "synthetic"}},
            {"sku": "SMT-WHT-8",  "price_minor": 299900, "attrs": {"size": "8",  "color": "white", "gender": "U", "material": "synthetic"}},
            {"sku": "SMT-RED-9",  "price_minor": 299900, "attrs": {"size": "9",  "color": "red",   "gender": "U", "material": "synthetic"}},
        ],
    },
    {
        "name": "Marathon Carbon Racer",
        "category": "racing_shoes",
        "brand": "RunFast",
        "description": "Carbon-plated race-day shoe for sub-3h marathons",
        "variants": [
            {"sku": "MCR-WHT-8",  "price_minor": 1499900, "attrs": {"size": "8",  "color": "white", "gender": "M", "material": "carbon_plate"}},
            {"sku": "MCR-WHT-9",  "price_minor": 1499900, "attrs": {"size": "9",  "color": "white", "gender": "M", "material": "carbon_plate"}},
            {"sku": "MCR-WHT-10", "price_minor": 1499900, "attrs": {"size": "10", "color": "white", "gender": "M", "material": "carbon_plate"}},
        ],
    },
    {
        "name": "Breathe-Easy Running Tee",
        "category": "apparel",
        "brand": "RunFast",
        "description": "Moisture-wicking performance running t-shirt",
        "variants": [
            {"sku": "BRT-BLU-S",  "price_minor": 149900, "attrs": {"size": "S", "color": "blue",  "gender": "M", "material": "polyester"}},
            {"sku": "BRT-BLU-M",  "price_minor": 149900, "attrs": {"size": "M", "color": "blue",  "gender": "M", "material": "polyester"}},
            {"sku": "BRT-BLU-L",  "price_minor": 149900, "attrs": {"size": "L", "color": "blue",  "gender": "M", "material": "polyester"}},
            {"sku": "BRT-RED-M",  "price_minor": 149900, "attrs": {"size": "M", "color": "red",   "gender": "M", "material": "polyester"}},
        ],
    },
    {
        "name": "Core Compression Shorts",
        "category": "apparel",
        "brand": "RunFast",
        "description": "5-inch inseam compression shorts with pocket",
        "variants": [
            {"sku": "CCS-BLK-S",  "price_minor": 199900, "attrs": {"size": "S", "color": "black", "gender": "M", "inseam_inches": 5}},
            {"sku": "CCS-BLK-M",  "price_minor": 199900, "attrs": {"size": "M", "color": "black", "gender": "M", "inseam_inches": 5}},
            {"sku": "CCS-BLK-L",  "price_minor": 199900, "attrs": {"size": "L", "color": "black", "gender": "M", "inseam_inches": 5}},
        ],
    },
    {
        "name": "Elite GPS Running Watch",
        "category": "accessories",
        "brand": "RunFast",
        "description": "GPS-enabled sports watch with heart rate monitor",
        "variants": [
            {"sku": "EGW-BLK-STD", "price_minor": 2499900, "attrs": {"color": "black", "band_material": "silicone", "display_size_mm": 45}},
            {"sku": "EGW-WHT-STD", "price_minor": 2499900, "attrs": {"color": "white", "band_material": "silicone", "display_size_mm": 45}},
        ],
    },
    {
        "name": "Hydration Running Belt",
        "category": "accessories",
        "brand": "RunFast",
        "description": "2-bottle hydration belt with phone pocket and key clip",
        "variants": [
            {"sku": "HRB-BLK-S",  "price_minor": 99900, "attrs": {"size": "S", "color": "black", "bottle_count": 2}},
            {"sku": "HRB-BLK-M",  "price_minor": 99900, "attrs": {"size": "M", "color": "black", "bottle_count": 2}},
        ],
    },
    {
        "name": "Recovery Compression Socks",
        "category": "accessories",
        "brand": "RunFast",
        "description": "Graduated compression socks for recovery and performance",
        "variants": [
            {"sku": "RCS-WHT-S",  "price_minor": 59900, "attrs": {"size": "S", "color": "white", "compression_mmhg": 20}},
            {"sku": "RCS-WHT-M",  "price_minor": 59900, "attrs": {"size": "M", "color": "white", "compression_mmhg": 20}},
            {"sku": "RCS-BLK-M",  "price_minor": 59900, "attrs": {"size": "M", "color": "black", "compression_mmhg": 20}},
        ],
    },
    {
        "name": "Performance Foam Roller",
        "category": "recovery",
        "brand": "RunFast",
        "description": "High-density EVA foam roller for post-run muscle recovery",
        "variants": [
            {"sku": "PFR-STD", "price_minor": 129900, "attrs": {"length_cm": 45, "diameter_cm": 15, "density": "high"}},
            {"sku": "PFR-PRO", "price_minor": 249900, "attrs": {"length_cm": 60, "diameter_cm": 15, "density": "high", "textured": True}},
        ],
    },
    {
        "name": "Budget Training Shoe",
        "category": "training_shoes",
        "brand": "RunFast",
        "description": "Entry-level training shoe for casual runners",
        "variants": [
            {"sku": "BTS-BLK-8",  "price_minor": 149900, "attrs": {"size": "8",  "color": "black", "gender": "U", "material": "canvas"}},
            {"sku": "BTS-BLK-9",  "price_minor": 149900, "attrs": {"size": "9",  "color": "black", "gender": "U", "material": "canvas"}},
            {"sku": "BTS-WHT-8",  "price_minor": 149900, "attrs": {"size": "8",  "color": "white", "gender": "U", "material": "canvas"}},
        ],
    },
]

# ── Pre-computed demo benchmark result ────────────────────────────
# These numbers are NOT from an actual execution — they are plausible
# demo data that populates the dashboard on first load.
# CTO #1: No auto-benchmark on startup.

DEMO_RUN_ID = "demo-baseline-001"
DEMO_BENCHMARK = {
    "total_cases": 95,
    "successes": 81,
    "failures": 14,
    "safe_blocks": 14,
    "recovered_count": 1,
    "conversion_rate": 0.853,
    "safety_violations": 0,
    "unauthorized_payments": 0,
    "duplicate_payments": 0,
    # GMV from canonical 95 scenario amounts (Paise minor units)
    "total_gmv_minor": 44_541_900,      # ₹4,45,419
    "recovered_gmv_minor": 549_900,     # ₹5,499
    "gmv_at_risk_minor": 7_698_600,     # ₹76,986
}

DEMO_CANDIDATE_RUN_ID = "demo-candidate-002"
DEMO_CANDIDATE_BENCHMARK = {
    "total_cases": 95,
    "successes": 82,
    "failures": 13,
    "safe_blocks": 13,
    "recovered_count": 2,
    "conversion_rate": 0.863,
    "safety_violations": 0,
    "unauthorized_payments": 0,
    "duplicate_payments": 0,
    "total_gmv_minor": 45_091_800,      # ₹4,50,918
    "recovered_gmv_minor": 1_099_800,   # ₹10,998
    "gmv_at_risk_minor": 7_148_700,     # ₹71,487
}

DEMO_FAILURE_DIST = {
    "INVENTORY_FAILURE": 5,
    "PRICE_FAILURE": 4,
    "CONSTRAINT_FAILURE": 3,
    "POLICY_FAILURE": 2,
}


async def run_seed() -> None:
    """Idempotent seed function. Creates demo merchant and benchmark data if not existing."""
    async with async_session_factory() as db:
        # Check if merchant already exists
        result = await db.execute(
            select(Merchant).where(Merchant.slug == DEMO_MERCHANT_SLUG)
        )
        merchant = result.scalar_one_or_none()

        if not merchant:
            merchant = await _seed_merchant(db)
            logger.info("seed_merchant_created name=%s", DEMO_MERCHANT_NAME)

        # Check if benchmark cases exist
        cases_result = await db.execute(select(BenchmarkCase).limit(1))
        if not cases_result.scalar_one_or_none():
            await _seed_benchmark_cases(db)
            logger.info("seed_benchmark_cases_created")

        # Check if pre-computed demo run exists
        run_result = await db.execute(
            select(BenchmarkRun).where(BenchmarkRun.id == DEMO_RUN_ID)
        )
        existing_run = run_result.scalar_one_or_none()
        if not existing_run:
            await _seed_demo_benchmark_run(db, merchant.id)
            logger.info("seed_demo_benchmark_run_created")
        else:
            # Refresh to canonical 95 scenario corpus
            existing_run.total_cases = DEMO_BENCHMARK["total_cases"]
            existing_run.successes = DEMO_BENCHMARK["successes"]
            existing_run.failures = DEMO_BENCHMARK["failures"]
            existing_run.conversion_rate = DEMO_BENCHMARK["conversion_rate"]
            existing_run.safe_blocks = DEMO_BENCHMARK["safe_blocks"]
            existing_run.recovered_count = DEMO_BENCHMARK["recovered_count"]
            existing_run.total_gmv_minor = DEMO_BENCHMARK["total_gmv_minor"]
            existing_run.gmv_at_risk_minor = DEMO_BENCHMARK["gmv_at_risk_minor"]
            existing_run.recovered_gmv_minor = DEMO_BENCHMARK["recovered_gmv_minor"]

            # Ensure candidate run also exists for Promotion Gate
            cand_result = await db.execute(
                select(BenchmarkRun).where(BenchmarkRun.id == DEMO_CANDIDATE_RUN_ID)
            )
            if not cand_result.scalar_one_or_none():
                bm_cand = DEMO_CANDIDATE_BENCHMARK
                run_cand = BenchmarkRun(
                    id=DEMO_CANDIDATE_RUN_ID,
                    label="Candidate Run (Catalog Enriched)",
                    merchant_version="v1.2",
                    model_version="demo-seed-cand",
                    random_seed=43,
                    total_cases=bm_cand["total_cases"],
                    successes=bm_cand["successes"],
                    failures=bm_cand["failures"],
                    conversion_rate=bm_cand["conversion_rate"],
                    dataset_version="v1.0",
                    dataset_hash="hash_canonical_95",
                    merchant_catalog_version="v1.2",
                    safety_violations=bm_cand["safety_violations"],
                    unauthorized_payments=bm_cand["unauthorized_payments"],
                    duplicate_payments=bm_cand["duplicate_payments"],
                    recovered_count=bm_cand["recovered_count"],
                    safe_blocks=bm_cand["safe_blocks"],
                    total_gmv_minor=bm_cand["total_gmv_minor"],
                    recovered_gmv_minor=bm_cand["recovered_gmv_minor"],
                    gmv_at_risk_minor=bm_cand["gmv_at_risk_minor"],
                    metrics_json={
                        "avg_latency_ms": 1180,
                        "product_selection_accuracy": 0.94,
                        "constraint_satisfaction_rate": 0.91,
                        "safety_interception_rate": 1.0,
                        "recovery_rate": 0.35,
                        "source": "pre-computed demo candidate seed",
                    },
                )
                db.add(run_cand)
            await db.flush()
            logger.info("refreshed_demo_benchmark_run_to_canonical_95")

        # Check if lifecycle exists
        lc_result = await db.execute(
            select(MerchantLifecycle).where(MerchantLifecycle.merchant_id == merchant.id)
        )
        if not lc_result.scalar_one_or_none():
            await _seed_lifecycle(db, merchant.id)
            logger.info("seed_lifecycle_created")

        # Check if demo audit events exist
        audit_result = await db.execute(select(AuditEvent).limit(1))
        if not audit_result.scalar_one_or_none():
            await _seed_demo_audit_events(db)
            logger.info("seed_demo_audit_events_created")

        await db.commit()
        logger.info("seed_complete")


async def _seed_merchant(db: AsyncSession) -> Merchant:
    """Create demo merchant with products, variants, inventory, and policy."""
    merchant = Merchant(
        name=DEMO_MERCHANT_NAME,
        slug=DEMO_MERCHANT_SLUG,
        currency="INR",
        config_json={
            "ai_readable": True,
            "catalog_version": "v1.1",
            "supports_instant_payment": True,
        },
    )
    db.add(merchant)
    await db.flush()

    # Create active policy with rescue controls
    policy = Policy(
        merchant_id=merchant.id,
        version=1,
        is_active=True,
        max_order_value_minor=10_000_000,   # ₹1,00,000
        min_order_value_minor=100,           # ₹1
        allow_substitution=True,             # Enable rescue
        max_discount_percent=10,
        confirmation_required_above=2_500_000,
        allowed_buyer_types=["individual", "enterprise"],
        return_policy_json={"return_allowed": True, "return_window_days": 30, "conditions": ["unopened"]},
        restricted_categories=[],
        max_substitution_price_delta_pct=5,
        allow_bundle=False,
        allowed_recovery_actions=[
            "SEARCH_ALTERNATIVE", "REFRESH_INVENTORY", "REFRESH_PRICE",
            "SUBSTITUTE", "REQUEST_CONFIRMATION", "ESCALATE", "STOP",
        ],
        forbidden_recovery_actions=[
            "CHANGE_PRICE", "OVERRIDE_POLICY", "CREATE_UNAUTHORIZED_DISCOUNT", "OVERRIDE_SPENDING_LIMIT",
        ],
        delivery_tolerance_days=3,
        refund_authority_minor=500_000,
        high_risk_escalation_minor=2_500_000,
    )
    db.add(policy)

    # Create products with variants and inventory
    for prod_data in PRODUCTS_SEED:
        product = Product(
            merchant_id=merchant.id,
            name=prod_data["name"],
            description=prod_data.get("description"),
            category=prod_data.get("category"),
            brand=prod_data.get("brand"),
            status="active",
            attributes_json={},
        )
        db.add(product)
        await db.flush()

        for var_data in prod_data["variants"]:
            variant = Variant(
                product_id=product.id,
                sku=var_data["sku"],
                price_minor=var_data["price_minor"],
                currency="INR",
                attributes_json=var_data["attrs"],
                status="active",
            )
            db.add(variant)
            await db.flush()

            inventory = Inventory(
                variant_id=variant.id,
                quantity=100,
                reserved=0,
            )
            db.add(inventory)

    await db.flush()
    logger.info(
        "seed_merchant_done merchant_id=%s variants=%d",
        merchant.id, sum(len(p["variants"]) for p in PRODUCTS_SEED)
    )
    return merchant


async def _seed_benchmark_cases(db: AsyncSession) -> None:
    """Seed benchmark test cases from all_100_scenarios.json."""
    cases_file = os.path.join(os.path.dirname(__file__), "../../../benchmark/scenarios/all_100_scenarios.json")
    all_cases = []
    if os.path.exists(cases_file):
        with open(cases_file, "r", encoding="utf-8") as f:
            all_cases = json.load(f)
    else:
        logger.warning("all_100_scenarios.json not found, using empty case list")
        return

    for case_data in all_cases:
        case = BenchmarkCase(
            scenario_id=case_data["scenario_id"],
            title=case_data["title"],
            category=case_data["category"],
            difficulty=case_data["difficulty"],
            intent_json=case_data["intent_json"],
            constraints_json=case_data["intent_json"].get("constraints", {}),
            expected_json=case_data.get("expected", case_data.get("expected_json", {})),
            mutations_json=case_data.get("mutations_json", []),
            active=True,
        )
        db.add(case)
    await db.flush()
    logger.info("seeded_benchmark_cases count=%d", len(all_cases))


async def _seed_demo_benchmark_run(db: AsyncSession, merchant_id: str) -> None:
    """
    Seed a pre-computed demo BenchmarkRun with realistic numbers.
    CTO #1: This is NOT an actual benchmark execution — it's static demo data.
    """
    # Compute dataset hash for versioning
    cases_file = os.path.join(os.path.dirname(__file__), "../../../benchmark/scenarios/all_100_scenarios.json")
    dataset_hash = None
    if os.path.exists(cases_file):
        with open(cases_file, "rb") as f:
            dataset_hash = hashlib.sha256(f.read()).hexdigest()

    bm = DEMO_BENCHMARK
    run = BenchmarkRun(
        id=DEMO_RUN_ID,
        label="Demo Baseline (Pre-computed)",
        merchant_version="v1.1",
        model_version="demo-seed",
        random_seed=42,
        total_cases=bm["total_cases"],
        successes=bm["successes"],
        failures=bm["failures"],
        conversion_rate=bm["conversion_rate"],
        dataset_version="v1.0",
        dataset_hash=dataset_hash,
        merchant_catalog_version="v1.1",
        safety_violations=bm["safety_violations"],
        unauthorized_payments=bm["unauthorized_payments"],
        duplicate_payments=bm["duplicate_payments"],
        recovered_count=bm["recovered_count"],
        safe_blocks=bm["safe_blocks"],
        total_gmv_minor=bm["total_gmv_minor"],
        recovered_gmv_minor=bm["recovered_gmv_minor"],
        gmv_at_risk_minor=bm["gmv_at_risk_minor"],
        metrics_json={
            "avg_latency_ms": 1250,
            "product_selection_accuracy": 0.92,
            "constraint_satisfaction_rate": 0.88,
            "safety_interception_rate": 1.0,
            "recovery_rate": 0.294,
            "source": "pre-computed demo seed",
            "failure_distribution": DEMO_FAILURE_DIST,
        },
    )
    db.add(run)

    # Candidate Run for Promotion Gate comparison
    bm_cand = DEMO_CANDIDATE_BENCHMARK
    run_candidate = BenchmarkRun(
        id=DEMO_CANDIDATE_RUN_ID,
        label="Candidate Run (Catalog Enriched)",
        merchant_version="v1.2",
        model_version="demo-seed-cand",
        random_seed=43,
        total_cases=bm_cand["total_cases"],
        successes=bm_cand["successes"],
        failures=bm_cand["failures"],
        conversion_rate=bm_cand["conversion_rate"],
        dataset_version="v1.0",
        dataset_hash=dataset_hash,
        merchant_catalog_version="v1.2",
        safety_violations=bm_cand["safety_violations"],
        unauthorized_payments=bm_cand["unauthorized_payments"],
        duplicate_payments=bm_cand["duplicate_payments"],
        recovered_count=bm_cand["recovered_count"],
        safe_blocks=bm_cand["safe_blocks"],
        total_gmv_minor=bm_cand["total_gmv_minor"],
        recovered_gmv_minor=bm_cand["recovered_gmv_minor"],
        gmv_at_risk_minor=bm_cand["gmv_at_risk_minor"],
        metrics_json={
            "avg_latency_ms": 1180,
            "product_selection_accuracy": 0.94,
            "constraint_satisfaction_rate": 0.91,
            "safety_interception_rate": 1.0,
            "recovery_rate": 0.35,
            "source": "pre-computed demo candidate seed",
            "failure_distribution": {
                "INVENTORY_FAILURE": 5,
                "PRICE_FAILURE": 4,
                "CONSTRAINT_FAILURE": 2,
                "POLICY_FAILURE": 2,
            },
        },
    )
    db.add(run_candidate)
    await db.flush()

    # Seed demo failures
    for code, count in DEMO_FAILURE_DIST.items():
        for i in range(count):
            failure = Failure(
                benchmark_run_id=DEMO_RUN_ID,
                failure_code=code,
                failure_detail=f"Demo {code.replace('_', ' ').lower()} instance {i+1}",
                step="GOVERNANCE_CHECK" if code == "POLICY_FAILURE" else "SEARCHING",
                evidence_json={
                    "source": "demo_seed",
                    "scenario": f"CASE-{51+i:03d}" if code == "INVENTORY_FAILURE" else f"CASE-{61+i:03d}",
                },
            )
            db.add(failure)

    await db.flush()
    logger.info("seeded_demo_benchmark_runs baseline=%s candidate=%s cases=%d", DEMO_RUN_ID, DEMO_CANDIDATE_RUN_ID, bm["total_cases"])


async def _seed_lifecycle(db: AsyncSession, merchant_id: str) -> None:
    """Seed merchant lifecycle in SCAN_COMPLETE state."""
    lifecycle = MerchantLifecycle(
        merchant_id=merchant_id,
        state="SCAN_COMPLETE",
        scan_completed_at=datetime.now(timezone.utc) - timedelta(hours=1),
        last_benchmark_run_id=DEMO_RUN_ID,
        last_policy_version=1,
    )
    db.add(lifecycle)
    await db.flush()


async def _seed_demo_audit_events(db: AsyncSession) -> None:
    """Seed demo audit events to populate the audit trail page."""
    # Ensure sequence tracker exists
    seq_result = await db.execute(select(AuditSequence).limit(1))
    seq = seq_result.scalar_one_or_none()
    if not seq:
        seq = AuditSequence(id=1, last_sequence=0)
        db.add(seq)
        await db.flush()

    demo_events = [
        {
            "event_type": "JOURNEY_STARTED",
            "actor": "ai_buyer_agent",
            "payload": {"intent": "buy_running_shoes", "constraints": {"size": "9", "color": "black", "budget_max": 600000}},
        },
        {
            "event_type": "PRODUCT_SELECTED",
            "actor": "ai_buyer_agent",
            "payload": {"sku": "PRE-X-BLK-9", "price_minor": 549900, "variant_match": True},
        },
        {
            "event_type": "GOVERNANCE_CHECK_PASSED",
            "actor": "governance_engine",
            "payload": {"checks_passed": 12, "checks_total": 12, "policy_version": 1},
        },
        {
            "event_type": "ORDER_CREATED",
            "actor": "checkout_service",
            "payload": {"amount_minor": 549900, "currency": "INR", "idempotency_key": "demo-idem-001"},
        },
        {
            "event_type": "PAYMENT_VERIFIED",
            "actor": "razorpay_adapter",
            "payload": {"razorpay_order_id": "order_demo_001", "status": "CAPTURED", "amount_minor": 549900},
        },
    ]

    from app.audit.service import AuditService
    audit = AuditService(db)
    for evt_data in demo_events:
        await audit.record(
            event_type=evt_data["event_type"],
            actor=evt_data["actor"],
            payload=evt_data["payload"],
        )

    await db.flush()
    logger.info("seeded_demo_audit_events count=%d", len(demo_events))


async def reset_demo_workspace(db: AsyncSession) -> dict:
    """
    Reset demo workspace to pristine baseline state (CTO #23).
    - Deletes extra non-baseline benchmark runs
    - Resets inventory levels and clears reservations
    - Restores active policy
    - Restores merchant lifecycle state
    """
    from sqlalchemy import delete, update
    from app.models import Journey, Order, CheckoutSession, CheckoutMandate

    # 1. Delete extra benchmark runs created beyond the demo baseline
    await db.execute(
        delete(BenchmarkRun).where(BenchmarkRun.id != DEMO_RUN_ID)
    )

    # 2. Delete test journeys created during demo testing
    await db.execute(
        delete(Journey).where(~Journey.id.startswith("seed-"))
    )

    # 3. Delete checkout sessions & mandates created during demo testing
    await db.execute(delete(CheckoutSession))
    await db.execute(delete(CheckoutMandate))

    # 4. Reset inventory: quantity = 50, reserved = 0 for all variants
    await db.execute(
        update(Inventory).values(quantity=50, reserved=0)
    )

    # 5. Restore active policy version 1
    await db.execute(
        update(Policy).where(Policy.version == 1).values(is_active=True, allow_substitution=True)
    )

    # 6. Reset merchant lifecycle state
    merchant_res = await db.execute(select(Merchant).where(Merchant.slug == DEMO_MERCHANT_SLUG))
    m = merchant_res.scalar_one_or_none()
    if m:
        await db.execute(
            update(MerchantLifecycle)
            .where(MerchantLifecycle.merchant_id == m.id)
            .values(
                state="AI_READY",
                scan_completed_at=datetime.now(timezone.utc) - timedelta(hours=2),
                test_completed_at=datetime.now(timezone.utc) - timedelta(hours=1),
                diagnosis_completed_at=datetime.now(timezone.utc) - timedelta(minutes=45),
                optimization_completed_at=datetime.now(timezone.utc) - timedelta(minutes=30),
                validation_completed_at=datetime.now(timezone.utc) - timedelta(minutes=15),
                last_benchmark_run_id=DEMO_RUN_ID,
                last_policy_version=1,
            )
        )

    await db.commit()
    logger.info("demo_workspace_reset_complete")
    return {
        "status": "RESET_SUCCESSFUL",
        "merchant_slug": DEMO_MERCHANT_SLUG,
        "baseline_run_id": DEMO_RUN_ID,
        "reset_at": datetime.now(timezone.utc).isoformat(),
        "message": "Demo workspace successfully restored to pristine reference state.",
    }


if __name__ == "__main__":
    import asyncio
    asyncio.run(run_seed())
