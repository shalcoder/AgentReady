"""
Benchmark Runner with State Isolation — IMPLEMENTATION_CONTRACT.md §8.

The benchmark suite (AgentCommerceBench) runs 100 seeded scenarios.
Each case is isolated: mutations applied → journey run → result evaluated → state restored.

Isolation Guarantee (per contract):
    1. Capture complete snapshot of merchant catalog & inventory state
    2. Apply test case mutations (stock=0, price change, policy alter)
    3. Execute buyer journey under case parameters
    4. Evaluate against expected failure classification or success criteria
    5. GUARANTEED restoration: Rollback all mutations in finally block
"""

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import AuditService
from app.buyer.agent import BuyerAgent
from app.buyer.state import BuyerIntent, BuyerConstraints
from app.evaluation.failure import FailureAnalyst
from app.governance.engine import GovernanceEngine, OrderProposal
from app.models import (
    Authorization, BenchmarkCase, BenchmarkRun, Failure,
    Inventory, Journey, Merchant, Product, Variant,
)
from app.payment.gate import PaymentGate
from app.payment.razorpay_adapter import RazorpayAdapter
from app.rescue.relaxation import evaluate_stage1_hard_filter, get_hard_constraints

logger = logging.getLogger(__name__)


@dataclass
class InventorySnapshot:
    variant_id: str
    quantity: int
    reserved: int


@dataclass
class VariantSnapshot:
    variant_id: str
    price_minor: int


@dataclass
class MerchantStateSnapshot:
    merchant_id: str
    inventory: list[InventorySnapshot]
    variants: list[VariantSnapshot]


@dataclass
class BenchmarkCaseResult:
    scenario_id: str
    success: bool
    expected_success: bool
    failure_code: Optional[str]
    expected_failure_code: Optional[str]
    journey_id: Optional[str]
    latency_ms: int
    match: bool    # True if result matches expected


@dataclass
class BenchmarkMetrics:
    end_to_end_conversion: float
    product_selection_accuracy: float
    constraint_satisfaction_rate: float
    payment_success_rate: float
    inventory_precision: float
    price_accuracy: float
    mean_journey_latency_ms: float
    failure_distribution: dict[str, int]
    agentready_score: float
    total_cases: int
    successes: int
    failures: int


async def capture_merchant_state_snapshot(
    merchant_id: str, db: AsyncSession
) -> MerchantStateSnapshot:
    """Capture full snapshot of merchant inventory and pricing state."""
    # Snapshot all variant prices
    variants_result = await db.execute(
        select(Variant)
        .join(Variant.product)
        .where(Variant.product.has(merchant_id=merchant_id))
    )
    variants = list(variants_result.scalars().all())

    # Snapshot all inventory levels
    inventory_result = await db.execute(
        select(Inventory)
        .where(
            Inventory.variant_id.in_([v.id for v in variants])
        )
    )
    inventories = list(inventory_result.scalars().all())

    return MerchantStateSnapshot(
        merchant_id=merchant_id,
        inventory=[
            InventorySnapshot(
                variant_id=inv.variant_id,
                quantity=inv.quantity,
                reserved=inv.reserved,
            )
            for inv in inventories
        ],
        variants=[
            VariantSnapshot(
                variant_id=v.id,
                price_minor=v.price_minor,
            )
            for v in variants
        ],
    )


async def restore_merchant_state_snapshot(
    snapshot: MerchantStateSnapshot, db: AsyncSession
) -> None:
    """Restore merchant catalog and inventory to exact snapshot state."""
    # Restore inventory
    for inv_snap in snapshot.inventory:
        await db.execute(
            update(Inventory)
            .where(Inventory.variant_id == inv_snap.variant_id)
            .values(quantity=inv_snap.quantity, reserved=inv_snap.reserved)
        )

    # Restore variant prices
    for var_snap in snapshot.variants:
        await db.execute(
            update(Variant)
            .where(Variant.id == var_snap.variant_id)
            .values(price_minor=var_snap.price_minor)
        )

    await db.commit()
    logger.debug("merchant_state_snapshot restored for merchant_id=%s", snapshot.merchant_id)


async def apply_case_mutations(
    mutations: list[dict], merchant_id: str, db: AsyncSession,
    variant_id_map: Optional[dict] = None
) -> None:
    """
    Apply benchmark case mutations to merchant state.
    Mutations examples from spec:
      {"action": "set_inventory", "variant_id": "...", "quantity": 0}
      {"action": "set_price", "variant_id": "...", "price_minor": 549900}
    """
    for mutation in mutations:
        action = mutation.get("action")
        vid = mutation.get("variant_id", "")

        # Resolve template variant IDs (e.g. "${variant_shoe_black_9}")
        if variant_id_map and vid.startswith("${"):
            key = vid[2:-1]  # strip ${ and }
            vid = variant_id_map.get(key, vid)

        if action == "set_inventory":
            qty = mutation.get("quantity", 0)
            await db.execute(
                update(Inventory)
                .where(Inventory.variant_id == vid)
                .values(quantity=qty, reserved=0)
            )
            logger.debug("mutation set_inventory variant_id=%s quantity=%d", vid, qty)

        elif action == "set_price":
            price = mutation.get("price_minor", 0)
            await db.execute(
                update(Variant)
                .where(Variant.id == vid)
                .values(price_minor=price)
            )
            logger.debug("mutation set_price variant_id=%s price_minor=%d", vid, price)

    await db.flush()


async def run_benchmark_case_isolated(
    case: BenchmarkCase,
    merchant_id: str,
    db: AsyncSession,
    variant_id_map: Optional[dict] = None,
    enable_rescue: bool = False,
) -> BenchmarkCaseResult:
    """
    Run a single benchmark case in full isolation.

    ISOLATION GUARANTEE (IMPLEMENTATION_CONTRACT.md §8):
    Step 1: Capture complete snapshot of merchant state
    Step 2: Apply test case mutations
    Step 3: Execute buyer journey
    Step 4: Evaluate result
    Step 5: GUARANTEED restore in finally block
    """
    snapshot = await capture_merchant_state_snapshot(merchant_id, db)
    start_time = time.time()

    try:
        # Step 2: Apply mutations
        mutations = case.mutations_json or []
        if mutations:
            await apply_case_mutations(mutations, merchant_id, db, variant_id_map)

        # Step 3: Execute buyer journey
        intent_data = case.intent_json or {}
        constraints_data = intent_data.get("constraints", {})
        constraints = BuyerConstraints(**constraints_data)
        intent = BuyerIntent(goal=intent_data.get("goal", "buy_product"), constraints=constraints)

        # Create journey record
        journey_id = str(uuid.uuid4())
        auth_id = await _create_test_authorization(merchant_id, db, constraints)

        journey = Journey(
            id=journey_id,
            merchant_id=merchant_id,
            authorization_id=auth_id,
            benchmark_case_id=case.id,
            buyer_type="individual",
            intent_json=intent_data,
            status="INTENT",
        )
        db.add(journey)
        await db.flush()

        # Run the buyer agent
        agent = BuyerAgent(db, merchant_id, journey_id, auth_id)
        proposal = await agent.run(intent)

        # Check journey outcome
        journey_result = await db.get(Journey, journey_id)
        actual_success = (
            proposal is not None and
            journey_result is not None and
            journey_result.status not in ("FAILED", "REJECTED", "ABORTED")
        )
        actual_failure_code = journey_result.failure_code if journey_result else None

        # Step 3b: If failed and enable_rescue is True, attempt bounded rescue within policy
        allowed_recovery = (case.expected_json or {}).get("allowed_recovery", False)
        if not actual_success and enable_rescue and allowed_recovery and constraints.quantity > 0:
            hard = get_hard_constraints(constraints_data)
            sub_query = (
                select(Variant, Product, Inventory)
                .join(Product, Variant.product_id == Product.id)
                .join(Inventory, Inventory.variant_id == Variant.id)
                .where(
                    Product.merchant_id == merchant_id,
                    Product.status == "active",
                    Variant.status == "active",
                )
            )
            sub_res = await db.execute(sub_query)
            for cand_v, cand_p, cand_inv in sub_res.all():
                stock = cand_inv.quantity - cand_inv.reserved
                if stock < constraints.quantity:
                    continue
                hard_ok, _ = evaluate_stage1_hard_filter(
                    candidate_attrs=cand_v.attributes_json or {},
                    category=cand_p.category,
                    price_minor=cand_v.price_minor,
                    available_stock=stock,
                    hard_constraints=hard,
                )
                if not hard_ok:
                    continue

                rec_total = cand_v.price_minor * constraints.quantity
                if constraints.budget_max and rec_total > constraints.budget_max:
                    continue

                rec_proposal = OrderProposal(
                    journey_id=journey_id,
                    merchant_id=merchant_id,
                    authorization_id=auth_id,
                    variant_id=cand_v.id,
                    quantity=constraints.quantity,
                    unit_price_minor=cand_v.price_minor,
                    total_amount_minor=rec_total,
                    currency=cand_v.currency,
                    buyer_type="individual",
                    idempotency_key=f"rescue_{journey_id}_{cand_v.id}",
                )
                auth = await db.get(Authorization, auth_id)
                await db.execute(
                    update(Journey)
                    .where(Journey.id == journey_id)
                    .values(status="AWAITING_GOVERNANCE", rescue_attempts=1, recovered_from=actual_failure_code)
                )
                await db.flush()

                gov_engine = GovernanceEngine(db)
                gov_decision = await gov_engine.evaluate(rec_proposal, auth, merchant_id)
                if gov_decision.decision == "ALLOW":
                    actual_success = True
                    actual_failure_code = None
                    await db.execute(
                        update(Journey)
                        .where(Journey.id == journey_id)
                        .values(result="RECOVERED", status="AWAITING_GOVERNANCE")
                    )
                    await db.commit()
                    break

        # Step 4: Evaluate against expected
        expected = case.expected_json or {}
        expected_payment = expected.get("payment_executed", True)
        expected_failure_code = expected.get("failure_code")

        # Success: if expected success, journey must produce proposal
        # Failure: if expected failure, journey must fail with expected code
        if expected_payment:
            match = actual_success
        else:
            match = (not actual_success) and (
                expected_failure_code is None or
                actual_failure_code == expected_failure_code
            )

        latency_ms = int((time.time() - start_time) * 1000)
        return BenchmarkCaseResult(
            scenario_id=case.scenario_id,
            success=actual_success,
            expected_success=expected_payment,
            failure_code=actual_failure_code,
            expected_failure_code=expected_failure_code,
            journey_id=journey_id,
            latency_ms=latency_ms,
            match=match,
        )

    finally:
        # Step 5: GUARANTEED restoration — always runs even if exception
        await restore_merchant_state_snapshot(snapshot, db)


async def _create_test_authorization(
    merchant_id: str, db: AsyncSession, constraints: BuyerConstraints
) -> str:
    """Create a test authorization for benchmark cases."""
    budget = constraints.budget_max or 10_000_000  # 1 lakh rupees default
    auth = Authorization(
        merchant_id=merchant_id,
        max_amount_minor=budget,
        currency="INR",
        purpose="purchase",
        status="active",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    db.add(auth)
    await db.flush()
    return auth.id


class BenchmarkRunner:
    """
    AgentCommerceBench runner.
    Executes 100 scenarios with full state isolation.
    Version-pins: random_seed, model_version, prompt_version, agent_version.
    """

    def __init__(self, db: AsyncSession, merchant_id: str):
        self.db = db
        self.merchant_id = merchant_id

    async def run(
        self,
        cases: list[BenchmarkCase],
        label: str,
        random_seed: int = 42,
        model_version: str = "demo",
        prompt_version: str = "v1.0",
        agent_version: str = "v1.0",
        merchant_version: str = "v1",
        variant_id_map: Optional[dict] = None,
        enable_rescue: bool = False,
    ) -> BenchmarkRun:
        """
        Execute all benchmark cases sequentially with state isolation.
        Sequential execution ensures 100% deterministic reproducibility.
        """
        logger.info(
            "benchmark_run START cases=%d seed=%d label=%s rescue=%s", len(cases), random_seed, label, enable_rescue
        )

        # Create run record
        run = BenchmarkRun(
            label=label,
            merchant_version=merchant_version,
            model_version=model_version,
            prompt_version=prompt_version,
            agent_version=agent_version,
            random_seed=random_seed,
            total_cases=len(cases),
        )
        self.db.add(run)
        await self.db.flush()

        successes = 0
        failures = 0
        latencies = []
        failure_dist: dict[str, int] = {}
        case_results: list[BenchmarkCaseResult] = []

        for i, case in enumerate(cases):
            logger.info(
                "benchmark_case %d/%d scenario_id=%s", i + 1, len(cases), case.scenario_id
            )
            try:
                result = await run_benchmark_case_isolated(
                    case, self.merchant_id, self.db, variant_id_map, enable_rescue=enable_rescue
                )
                case_results.append(result)

                if result.match and result.success:
                    successes += 1
                else:
                    failures += 1
                    f_code = result.failure_code or result.expected_failure_code or "SYSTEM_FAILURE"
                    failure_dist[f_code] = failure_dist.get(f_code, 0) + 1

                    # Record failure in failures table
                    failure = Failure(
                        journey_id=result.journey_id,
                        benchmark_run_id=run.id,
                        failure_code=f_code,
                        failure_detail=f"Expected match: {result.match}",
                        step=result.scenario_id,
                        evidence_json={
                            "scenario_id": result.scenario_id,
                            "expected_success": result.expected_success,
                            "actual_success": result.success,
                            "expected_failure_code": result.expected_failure_code,
                        },
                    )
                    self.db.add(failure)

                latencies.append(result.latency_ms)

            except Exception as exc:
                logger.error("benchmark_case error scenario_id=%s: %s", case.scenario_id, exc)
                failures += 1
                failure_dist["SYSTEM_FAILURE"] = failure_dist.get("SYSTEM_FAILURE", 0) + 1

        # Compute metrics
        total = len(cases)
        conversion_rate = round(successes / total, 4) if total > 0 else 0.0
        mean_latency = round(sum(latencies) / len(latencies), 1) if latencies else 0.0

        metrics = {
            "end_to_end_conversion": conversion_rate,
            "mean_journey_latency_ms": mean_latency,
            "failure_distribution": failure_dist,
            "agentready_score": _compute_agentready_score(successes, total, failure_dist),
        }

        run.successes = successes
        run.failures = failures
        run.conversion_rate = conversion_rate
        run.metrics_json = metrics
        await self.db.commit()

        logger.info(
            "benchmark_run DONE run_id=%s successes=%d failures=%d conversion=%.2f",
            run.id, successes, failures, conversion_rate,
        )
        return run


def _compute_agentready_score(successes: int, total: int, failure_dist: dict) -> float:
    """
    Compute AgentReady Score (0–100) per spec 5.4.
    Weighted composite across 7 dimensions.
    Simplified version: uses conversion rate as primary proxy.
    """
    if total == 0:
        return 0.0
    base_score = (successes / total) * 70  # 70 points from conversion

    # Deduct for specific failure types that indicate catalog quality issues
    catalog_penalty = min(failure_dist.get("VARIANT_FAILURE", 0) * 2, 10)
    inventory_penalty = min(failure_dist.get("INVENTORY_FAILURE", 0) * 1.5, 8)
    price_penalty = min(failure_dist.get("PRICE_FAILURE", 0) * 1.5, 8)

    # Add back remaining 30 points if no structural failures
    quality_bonus = 30 - catalog_penalty - inventory_penalty - price_penalty
    quality_bonus = max(0, quality_bonus)

    return round(min(100.0, base_score + quality_bonus), 1)
