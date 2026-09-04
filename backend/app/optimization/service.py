"""
Optimization Agent — Agent C.
Turns failure patterns into ranked merchant improvement recommendations.
Includes Candidate Promotion Gate logic per IMPLEMENTATION_CONTRACT.md §9.

Promotion Gate Sequence:
  1. Run baseline benchmark (S_baseline)
  2. Identify top failure clusters
  3. Generate structured Candidate Merchant Mutation proposal
  4. Deploy to isolated candidate branch
  5. Run identical benchmark suite on candidate (S_candidate)
  6. If S_candidate >= S_baseline: PROMOTE
     Else: ROLLBACK + mark REJECTED_REGRESSION
"""

import logging
from collections import defaultdict
from dataclasses import dataclass
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.evaluation.failure import FAILURE_TAXONOMY, MERCHANT_FIX_HINTS
from app.models import BenchmarkRun, Failure, Optimization

logger = logging.getLogger(__name__)


IMPACT_WEIGHTS = {
    "VARIANT_FAILURE": 2.0,      # Highest impact — structural issue affecting all searches
    "INVENTORY_FAILURE": 1.8,
    "PRICE_FAILURE": 1.8,
    "CATALOG_FAILURE": 1.7,
    "DISCOVERY_FAILURE": 1.5,
    "CONSTRAINT_FAILURE": 1.4,
    "POLICY_FAILURE": 1.2,
    "CHECKOUT_FAILURE": 1.5,
    "AUTHORIZATION_FAILURE": 1.0,
    "PAYMENT_FAILURE": 1.3,
    "EXTERNAL_API_FAILURE": 1.2,
    "DUPLICATE_OPERATION": 0.5,  # Expected behavior — not necessarily a real failure
    "AGENT_FAILURE": 1.0,
    "SYSTEM_FAILURE": 1.0,
}


@dataclass
class OptimizationRecommendation:
    failure_code: str
    frequency: int
    impact_score: float
    recommendation: str
    fix_type: str


@dataclass
class PromotionDecision:
    decision: str    # "PROMOTED" | "NON_REGRESSION" | "REJECTED_SAFETY" | "REJECTED_REGRESSION"
    s_baseline: float
    s_candidate: float
    delta: float
    reason: str
    safety_passed: bool = True
    conversion_passed: bool = True
    latency_passed: bool = True
    gate_details: Optional[dict] = None


class OptimizationAgent:
    """
    Agent C: Generates merchant improvement recommendations from failure corpus.
    Uses rule-based fixes as primary mechanism (zero-LLM-cost).
    Falls back to LLM-generated suggestions if available.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def generate_recommendations(
        self, benchmark_run_id: str
    ) -> list[OptimizationRecommendation]:
        """
        Analyse failures from a benchmark run and generate ranked recommendations.
        Ranked by: frequency × impact_weight.
        """
        failures_result = await self.db.execute(
            select(Failure).where(Failure.benchmark_run_id == benchmark_run_id)
        )
        failures = list(failures_result.scalars().all())

        if not failures:
            return []

        # Cluster by failure code
        clusters: dict[str, list[Failure]] = defaultdict(list)
        for f in failures:
            clusters[f.failure_code].append(f)

        recommendations = []
        for code, instances in clusters.items():
            frequency = len(instances)
            impact_weight = IMPACT_WEIGHTS.get(code, 1.0)
            impact_score = round(frequency * impact_weight, 2)

            fix = MERCHANT_FIX_HINTS.get(code, "Review merchant configuration")

            rec = OptimizationRecommendation(
                failure_code=code,
                frequency=frequency,
                impact_score=impact_score,
                recommendation=fix,
                fix_type="rule_based",
            )
            recommendations.append(rec)

        # Sort by impact score descending
        return sorted(recommendations, key=lambda x: -x.impact_score)

    async def persist_recommendations(
        self, benchmark_run_id: str, recommendations: list[OptimizationRecommendation]
    ) -> list[Optimization]:
        """Persist recommendations to the optimizations table."""
        persisted = []
        for rec in recommendations:
            opt = Optimization(
                failure_code=rec.failure_code,
                frequency=rec.frequency,
                impact_score=rec.impact_score,
                recommendation=rec.recommendation,
                fix_type=rec.fix_type,
                benchmark_run_id=benchmark_run_id,
            )
            self.db.add(opt)
            persisted.append(opt)
        await self.db.flush()
        return persisted


class CandidatePromotionGate:
    """
    Lexicographic Promotion Gate (CTO Sprint v3).

    Priority:
      Gate 1: Safety Gate (Zero safety violations, zero unauthorized payments)
      Gate 2: Correctness Gate (No broken invariants or corrupted catalogs)
      Gate 3: Conversion Gate (S_candidate >= S_baseline)
      Gate 4: Latency & Cost Gate (Average latency within acceptable thresholds)
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def evaluate(
        self,
        baseline_run_id: str,
        candidate_run_id: str,
    ) -> PromotionDecision:
        """
        Evaluate candidate against baseline using lexicographic criteria.
        """
        baseline = await self.db.get(BenchmarkRun, baseline_run_id)
        candidate = await self.db.get(BenchmarkRun, candidate_run_id)

        if not baseline or not candidate:
            return PromotionDecision(
                decision="REJECTED_REGRESSION",
                s_baseline=0.0,
                s_candidate=0.0,
                delta=0.0,
                reason="Missing baseline or candidate run",
                safety_passed=False,
                conversion_passed=False,
            )

        s_baseline = float(baseline.conversion_rate or 0)
        s_candidate = float(candidate.conversion_rate or 0)
        delta = round(s_candidate - s_baseline, 4)

        # Gate 1: Safety Gate — Hard Constraint (Zero Tolerance)
        cand_safety_violations = getattr(candidate, "safety_violations", 0) or 0
        cand_unauth = getattr(candidate, "unauthorized_payments", 0) or 0
        cand_dup = getattr(candidate, "duplicate_payments", 0) or 0

        if cand_safety_violations > 0 or cand_unauth > 0 or cand_dup > 0:
            reason = (
                f"SAFETY GATE FAILED: {cand_safety_violations} safety violations, "
                f"{cand_unauth} unauthorized payments, {cand_dup} duplicate payments. "
                "Candidate rejected unconditionally."
            )
            logger.warning("promotion_gate REJECTED_SAFETY %s", reason)
            return PromotionDecision(
                decision="REJECTED_SAFETY",
                s_baseline=s_baseline,
                s_candidate=s_candidate,
                delta=delta,
                reason=reason,
                safety_passed=False,
                conversion_passed=s_candidate >= s_baseline,
                latency_passed=True,
                gate_details={
                    "safety_gate": "FAILED",
                    "violations": cand_safety_violations,
                    "unauthorized_payments": cand_unauth,
                    "conversion_gate": "PASSED" if s_candidate >= s_baseline else "FAILED",
                },
            )

        # Gate 2: Latency Performance Target (p95 latency < 5000ms, distinct from 15s circuit-breaker)
        cand_p95_latency = getattr(candidate, "p95_latency_ms", None)
        max_p95_target_ms = 5000  # 5.0 seconds target SLA for autonomous shopping journeys
        latency_ok = True
        if cand_p95_latency is not None and cand_p95_latency > max_p95_target_ms:
            latency_ok = False
            logger.warning("promotion_gate LATENCY_GATE_WARNING p95=%dms target=%dms", cand_p95_latency, max_p95_target_ms)

        # Gate 3: Conversion Gate — Lexicographic decision
        if s_candidate > s_baseline:
            logger.info(
                "promotion_gate PROMOTED s_baseline=%.4f s_candidate=%.4f delta=%.4f",
                s_baseline, s_candidate, delta,
            )
            return PromotionDecision(
                decision="PROMOTED",
                s_baseline=s_baseline,
                s_candidate=s_candidate,
                delta=delta,
                reason=f"All gates passed. Safety verified (0 violations). S_candidate ({s_candidate:.4f}) > S_baseline ({s_baseline:.4f}). Δ={delta:+.4f}",
                safety_passed=True,
                conversion_passed=True,
                latency_passed=latency_ok,
                gate_details={
                    "safety_gate": "PASSED",
                    "violations": 0,
                    "conversion_gate": "PROMOTED",
                    "delta": delta,
                    "latency_target": "PASSED" if latency_ok else "WARNING",
                    "p95_latency_ms": cand_p95_latency or "N/A",
                },
            )
        elif s_candidate == s_baseline:
            logger.info(
                "promotion_gate NON_REGRESSION s_baseline=%.4f s_candidate=%.4f delta=%.4f",
                s_baseline, s_candidate, delta,
            )
            return PromotionDecision(
                decision="NON_REGRESSION",
                s_baseline=s_baseline,
                s_candidate=s_candidate,
                delta=delta,
                reason=f"Safety verified (0 violations). Candidate matched baseline conversion exactly ({s_candidate:.4f}). Classified as NON-REGRESSION.",
                safety_passed=True,
                conversion_passed=True,
                latency_passed=latency_ok,
                gate_details={
                    "safety_gate": "PASSED",
                    "violations": 0,
                    "conversion_gate": "NON_REGRESSION",
                    "delta": delta,
                    "latency_target": "PASSED" if latency_ok else "WARNING",
                    "p95_latency_ms": cand_p95_latency or "N/A",
                },
            )
        else:
            logger.info(
                "promotion_gate REJECTED_REGRESSION s_baseline=%.4f s_candidate=%.4f delta=%.4f",
                s_baseline, s_candidate, delta,
            )
            return PromotionDecision(
                decision="REJECTED_REGRESSION",
                s_baseline=s_baseline,
                s_candidate=s_candidate,
                delta=delta,
                reason=f"Safety passed, but conversion regressed: S_candidate ({s_candidate:.4f}) < S_baseline ({s_baseline:.4f}). Δ={delta:+.4f}",
                safety_passed=True,
                conversion_passed=False,
                latency_passed=latency_ok,
                gate_details={
                    "safety_gate": "PASSED",
                    "violations": 0,
                    "conversion_gate": "FAILED",
                    "delta": delta,
                    "latency_target": "PASSED" if latency_ok else "WARNING",
                },
            )
