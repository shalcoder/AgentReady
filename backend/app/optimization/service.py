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
    decision: str    # "PROMOTED" | "REJECTED_REGRESSION"
    s_baseline: float
    s_candidate: float
    delta: float
    reason: str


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
    Promotion Gate per IMPLEMENTATION_CONTRACT.md §9.

    Compares S_candidate vs S_baseline to decide whether to
    promote merchant catalog mutations or roll them back.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def evaluate(
        self,
        baseline_run_id: str,
        candidate_run_id: str,
    ) -> PromotionDecision:
        """
        Evaluate whether candidate outperforms baseline.
        Returns PromotionDecision with PROMOTED or REJECTED_REGRESSION.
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
            )

        s_baseline = float(baseline.conversion_rate or 0)
        s_candidate = float(candidate.conversion_rate or 0)
        delta = round(s_candidate - s_baseline, 4)

        if s_candidate >= s_baseline:
            logger.info(
                "promotion_gate PROMOTED s_baseline=%.4f s_candidate=%.4f delta=%.4f",
                s_baseline, s_candidate, delta,
            )
            return PromotionDecision(
                decision="PROMOTED",
                s_baseline=s_baseline,
                s_candidate=s_candidate,
                delta=delta,
                reason=f"S_candidate ({s_candidate:.4f}) >= S_baseline ({s_baseline:.4f}). Δ={delta:+.4f}",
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
                reason=f"S_candidate ({s_candidate:.4f}) < S_baseline ({s_baseline:.4f}). Regression detected.",
            )
