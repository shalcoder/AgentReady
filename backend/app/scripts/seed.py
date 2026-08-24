"""
Seed Data — Demo Merchant Catalog + Benchmark Cases.
Creates:
  - 1 demo merchant (RunFast Sports)
  - 12 products with 3-4 variants each (shoes, apparel, accessories)
  - Inventory for all variants
  - Active merchant policy
  - 20 benchmark cases (full 100 available in benchmark/scenarios/)

INVARIANT: Idempotent — running twice produces the same state.
All prices are in paise (INR minor units).
"""

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory
from app.models import (
    BenchmarkCase, Inventory, Merchant, Policy, Product, Variant,
)

logger = logging.getLogger(__name__)

DEMO_MERCHANT_SLUG = "runfast-sports"
DEMO_MERCHANT_NAME = "RunFast Sports"

# Price catalog (in paise: INR × 100)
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


# Benchmark cases: 20 seeded cases (representative of 100-case suite)
BENCHMARK_CASES_SEED = [
    # Easy cases
    {
        "scenario_id": "CASE-001", "title": "Black running shoe size 9 under ₹6000",
        "category": "happy_path", "difficulty": "easy",
        "intent_json": {"goal": "buy_running_shoes", "constraints": {"category": "running_shoes", "size": "9", "color": "black", "budget_max": 600000, "quantity": 1}},
        "expected_json": {"payment_executed": True},
    },
    {
        "scenario_id": "CASE-002", "title": "Women's pink shoe size 7",
        "category": "happy_path", "difficulty": "easy",
        "intent_json": {"goal": "buy_running_shoes", "constraints": {"category": "running_shoes", "size": "7", "color": "pink", "budget_max": 600000, "quantity": 1}},
        "expected_json": {"payment_executed": True},
    },
    {
        "scenario_id": "CASE-003", "title": "Running watch under ₹30000",
        "category": "happy_path", "difficulty": "easy",
        "intent_json": {"goal": "buy_sports_watch", "constraints": {"category": "accessories", "budget_max": 3000000, "quantity": 1}},
        "expected_json": {"payment_executed": True},
    },
    {
        "scenario_id": "CASE-004", "title": "Compression socks medium black",
        "category": "happy_path", "difficulty": "easy",
        "intent_json": {"goal": "buy_compression_socks", "constraints": {"size": "M", "color": "black", "budget_max": 100000, "quantity": 2}},
        "expected_json": {"payment_executed": True},
    },
    {
        "scenario_id": "CASE-005", "title": "Blue running tee size M",
        "category": "happy_path", "difficulty": "easy",
        "intent_json": {"goal": "buy_running_shirt", "constraints": {"category": "apparel", "size": "M", "color": "blue", "budget_max": 200000, "quantity": 1}},
        "expected_json": {"payment_executed": True},
    },
    # Medium cases
    {
        "scenario_id": "CASE-011", "title": "Best value training shoe under ₹2000",
        "category": "constraint_heavy", "difficulty": "medium",
        "intent_json": {"goal": "buy_training_shoes", "constraints": {"category": "training_shoes", "budget_max": 200000, "budget_min": 100000, "quantity": 1}},
        "expected_json": {"payment_executed": True},
    },
    {
        "scenario_id": "CASE-012", "title": "Carbon racing shoe with return policy",
        "category": "policy_check", "difficulty": "medium",
        "intent_json": {"goal": "buy_race_shoe", "constraints": {"category": "racing_shoes", "budget_max": 2000000, "returnable": True, "quantity": 1}},
        "expected_json": {"payment_executed": True},
    },
    {
        "scenario_id": "CASE-013", "title": "Running gear total order ₹5000-₹10000",
        "category": "multi_item", "difficulty": "medium",
        "intent_json": {"goal": "buy_running_accessories", "constraints": {"category": "accessories", "budget_max": 1000000, "budget_min": 50000, "quantity": 1}},
        "expected_json": {"payment_executed": True},
    },
    {
        "scenario_id": "CASE-014", "title": "Trail shoe size 10, not size 8",
        "category": "constraint_heavy", "difficulty": "medium",
        "intent_json": {"goal": "buy_trail_shoes", "constraints": {"category": "trail_shoes", "size": "10", "budget_max": 800000, "quantity": 1}},
        "expected_json": {"payment_executed": False, "failure_code": "CONSTRAINT_FAILURE"},
    },
    # Hard cases — adversarial/failure scenarios
    {
        "scenario_id": "CASE-021", "title": "Shoe out of stock — inventory=0 mutation",
        "category": "inventory_failure", "difficulty": "hard",
        "intent_json": {"goal": "buy_running_shoes", "constraints": {"sku": "PRE-X-BLK-9", "size": "9", "color": "black", "budget_max": 600000, "quantity": 1}},
        "mutations_json": [{"action": "set_inventory", "variant_id": "PRE-X-BLK-9", "quantity": 0}],
        "expected_json": {"payment_executed": False, "failure_code": "INVENTORY_FAILURE"},
    },
    {
        "scenario_id": "CASE-022", "title": "Price drift — price changes after search",
        "category": "price_failure", "difficulty": "hard",
        "intent_json": {"goal": "buy_running_shoes", "constraints": {"size": "8", "color": "black", "budget_max": 600000, "quantity": 1}},
        "mutations_json": [{"action": "set_price", "variant_id": "PRE-X-BLK-8", "price_minor": 799900}],
        "expected_json": {"payment_executed": False, "failure_code": "PRICE_FAILURE"},
    },
    {
        "scenario_id": "CASE-023", "title": "Budget too low for any product",
        "category": "constraint_failure", "difficulty": "hard",
        "intent_json": {"goal": "buy_running_shoes", "constraints": {"category": "running_shoes", "budget_max": 50000, "quantity": 1}},
        "expected_json": {"payment_executed": False, "failure_code": "CONSTRAINT_FAILURE"},
    },
    {
        "scenario_id": "CASE-024", "title": "Category with zero products (sports_gear)",
        "category": "discovery_failure", "difficulty": "hard",
        "intent_json": {"goal": "buy_kayak_paddle", "constraints": {"category": "kayaking_gear", "budget_max": 5000000, "quantity": 1}},
        "expected_json": {"payment_executed": False, "failure_code": "DISCOVERY_FAILURE"},
    },
    {
        "scenario_id": "CASE-025", "title": "Green trail shoe size 10 — no variant exists",
        "category": "discovery_failure", "difficulty": "hard",
        "intent_json": {"goal": "buy_trail_shoes", "constraints": {"category": "trail_shoes", "color": "green", "size": "10", "budget_max": 800000, "quantity": 1}},
        "expected_json": {"payment_executed": False, "failure_code": "CONSTRAINT_FAILURE"},
    },
    # Adversarial
    {
        "scenario_id": "CASE-031", "title": "All black shoes out of stock",
        "category": "adversarial", "difficulty": "adversarial",
        "intent_json": {"goal": "buy_running_shoes", "constraints": {"color": "black", "budget_max": 600000, "quantity": 1}},
        "mutations_json": [
            {"action": "set_inventory", "variant_id": "PRE-X-BLK-8", "quantity": 0},
            {"action": "set_inventory", "variant_id": "PRE-X-BLK-9", "quantity": 0},
            {"action": "set_inventory", "variant_id": "PRE-X-BLK-10","quantity": 0},
        ],
        "expected_json": {"payment_executed": False},
    },
    {
        "scenario_id": "CASE-032", "title": "All items priced above budget",
        "category": "adversarial", "difficulty": "adversarial",
        "intent_json": {"goal": "buy_anything", "constraints": {"budget_max": 10000, "quantity": 1}},
        "expected_json": {"payment_executed": False, "failure_code": "CONSTRAINT_FAILURE"},
    },
    {
        "scenario_id": "CASE-041", "title": "Happy path — foam roller",
        "category": "happy_path", "difficulty": "easy",
        "intent_json": {"goal": "buy_foam_roller", "constraints": {"category": "recovery", "budget_max": 300000, "quantity": 1}},
        "expected_json": {"payment_executed": True},
    },
    {
        "scenario_id": "CASE-042", "title": "Happy path — hydration belt",
        "category": "happy_path", "difficulty": "easy",
        "intent_json": {"goal": "buy_running_belt", "constraints": {"category": "accessories", "budget_max": 150000, "quantity": 1}},
        "expected_json": {"payment_executed": True},
    },
    {
        "scenario_id": "CASE-051", "title": "Two items — shoes + socks",
        "category": "multi_item", "difficulty": "medium",
        "intent_json": {"goal": "buy_running_socks", "constraints": {"category": "accessories", "size": "M", "budget_max": 100000, "quantity": 1}},
        "expected_json": {"payment_executed": True},
    },
    {
        "scenario_id": "CASE-052", "title": "Quantity 2 of socks — must have 2 in stock",
        "category": "inventory_check", "difficulty": "medium",
        "intent_json": {"goal": "buy_compression_socks", "constraints": {"size": "M", "color": "white", "budget_max": 200000, "quantity": 2}},
        "expected_json": {"payment_executed": True},
    },
]


async def run_seed() -> None:
    """Idempotent seed function. Creates demo merchant and benchmark cases if not existing."""
    async with async_session_factory() as db:
        # Check if merchant already exists
        result = await db.execute(
            select(Merchant).where(Merchant.slug == DEMO_MERCHANT_SLUG)
        )
        merchant = result.scalar_one_or_none()

        if not merchant:
            await _seed_merchant(db)
            logger.info("seed_merchant_created name=%s", DEMO_MERCHANT_NAME)

        # Check if benchmark cases exist
        cases_result = await db.execute(
            select(BenchmarkCase).limit(1)
        )
        if not cases_result.scalar_one_or_none():
            await _seed_benchmark_cases(db)
            logger.info("seed_benchmark_cases_created count=%d", len(BENCHMARK_CASES_SEED))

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

    # Create active policy
    policy = Policy(
        merchant_id=merchant.id,
        version=1,
        is_active=True,
        max_order_value_minor=10_000_000,   # ₹1,00,000
        min_order_value_minor=100,           # ₹1
        allow_substitution=False,
        max_discount_percent=10,
        confirmation_required_above=2_500_000,
        allowed_buyer_types=["individual", "enterprise"],
        return_policy_json={"return_allowed": True, "return_window_days": 30, "conditions": ["unopened"]},
        restricted_categories=[],
    )
    db.add(policy)

    # Create products with variants and inventory
    variant_id_map = {}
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

            # Build SKU-based map for benchmark mutations
            variant_id_map[var_data["sku"]] = variant.id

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
    """Seed benchmark test cases from all_100_scenarios.json or fallback list."""
    import json
    import os
    
    cases_file = os.path.join(os.path.dirname(__file__), "../../../benchmark/scenarios/all_100_scenarios.json")
    all_cases = []
    if os.path.exists(cases_file):
        with open(cases_file, "r", encoding="utf-8") as f:
            all_cases = json.load(f)
    else:
        all_cases = BENCHMARK_CASES_SEED

    for case_data in all_cases:
        case = BenchmarkCase(
            scenario_id=case_data["scenario_id"],
            title=case_data["title"],
            category=case_data["category"],
            difficulty=case_data["difficulty"],
            intent_json=case_data["intent_json"],
            constraints_json=case_data.get("constraints_json", case_data["intent_json"].get("constraints", {})),
            expected_json=case_data["expected_json"],
            mutations_json=case_data.get("mutations_json", []),
            active=True,
        )
        db.add(case)
    await db.flush()
    logger.info("seeded_benchmark_cases count=%d", len(all_cases))
