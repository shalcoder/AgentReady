"""
Benchmark & Optimization API Router
GET  /api/v1/benchmark/cases         — All benchmark scenarios
POST /api/v1/benchmark/run           — Execute benchmark run (async)
GET  /api/v1/benchmark/runs/{id}     — Run results + metrics
GET  /api/v1/benchmark/runs          — All runs
GET  /api/v1/failures                — Failure events for a run
POST /api/v1/optimization/analyze    — Generate recommendations for run
POST /api/v1/optimization/apply/{id} — Apply optimization
GET  /api/v1/metrics/dashboard       — Dashboard aggregates
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.benchmark.runner import BenchmarkRunner
from app.dependencies import get_db
from app.models import BenchmarkCase, BenchmarkRun, Failure, Optimization
from app.optimization.service import CandidatePromotionGate, OptimizationAgent

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["Benchmark & Optimization"])


class RunBenchmarkRequest(BaseModel):
    merchant_id: str
    label: Optional[str] = "Benchmark Run"
    random_seed: int = 42
    max_cases: Optional[int] = None
    category: Optional[str] = None


class AnalyzeRequest(BaseModel):
    benchmark_run_id: str


class ApplyOptimizationRequest(BaseModel):
    merchant_id: str


@router.get("/benchmark/cases")
async def get_benchmark_cases(
    category: Optional[str] = None,
    difficulty: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(BenchmarkCase).where(BenchmarkCase.active == True)
    if category:
        stmt = stmt.where(BenchmarkCase.category == category)
    if difficulty:
        stmt = stmt.where(BenchmarkCase.difficulty == difficulty)
    result = await db.execute(stmt)
    cases = result.scalars().all()
    return {
        "cases": [
            {
                "id": c.id,
                "scenario_id": c.scenario_id,
                "title": c.title,
                "category": c.category,
                "difficulty": c.difficulty,
                "intent_json": c.intent_json,
                "mutations_json": c.mutations_json,
                "expected_json": c.expected_json,
            }
            for c in cases
        ]
    }


@router.post("/benchmark/run", status_code=202)
async def run_benchmark(
    body: RunBenchmarkRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Execute AgentCommerceBench suite.
    Returns run_id immediately; runs asynchronously via BackgroundTasks.
    """
    stmt = select(BenchmarkCase).where(BenchmarkCase.active == True)
    if body.category:
        stmt = stmt.where(BenchmarkCase.category == body.category)
    result = await db.execute(stmt)
    cases = list(result.scalars().all())

    if body.max_cases:
        cases = cases[:body.max_cases]

    if not cases:
        raise HTTPException(404, "No benchmark cases found")

    # Resolve merchant slug to UUID if needed
    from app.models import Merchant
    m = await db.get(Merchant, body.merchant_id)
    if not m:
        slug_res = await db.execute(select(Merchant).where(Merchant.slug == body.merchant_id))
        m = slug_res.scalar_one_or_none()
    merchant_id = m.id if m else body.merchant_id

    # Run synchronously for now (async background for large suites)
    runner = BenchmarkRunner(db, merchant_id)
    run = await runner.run(
        cases=cases,
        label=body.label or "Benchmark Run",
        random_seed=body.random_seed,
    )

    return {
        "run_id": run.id,
        "label": run.label,
        "total_cases": run.total_cases,
        "successes": run.successes,
        "failures": run.failures,
        "conversion_rate": float(run.conversion_rate or 0),
        "metrics": run.metrics_json,
    }


@router.get("/benchmark/runs/{run_id}")
async def get_benchmark_run(run_id: str, db: AsyncSession = Depends(get_db)):
    run = await db.get(BenchmarkRun, run_id)
    if not run:
        raise HTTPException(404, "Benchmark run not found")
    return {
        "run_id": run.id,
        "label": run.label,
        "model_version": run.model_version,
        "total_cases": run.total_cases,
        "successes": run.successes,
        "failures": run.failures,
        "conversion_rate": float(run.conversion_rate or 0),
        "metrics": run.metrics_json,
        "created_at": run.created_at.isoformat() if run.created_at else None,
    }


@router.get("/benchmark/runs")
async def list_benchmark_runs(
    limit: int = 20, db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(BenchmarkRun).order_by(BenchmarkRun.created_at.desc()).limit(limit)
    )
    runs = result.scalars().all()
    return {
        "runs": [
            {
                "run_id": r.id,
                "label": r.label,
                "total_cases": r.total_cases,
                "successes": r.successes,
                "failures": r.failures,
                "conversion_rate": float(r.conversion_rate or 0),
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in runs
        ]
    }


@router.get("/failures")
async def get_failures(
    benchmark_run_id: Optional[str] = None,
    failure_code: Optional[str] = None,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Failure)
    if benchmark_run_id:
        stmt = stmt.where(Failure.benchmark_run_id == benchmark_run_id)
    if failure_code:
        stmt = stmt.where(Failure.failure_code == failure_code)
    stmt = stmt.order_by(Failure.created_at.desc()).limit(limit)
    result = await db.execute(stmt)
    failures = result.scalars().all()
    return {
        "failures": [
            {
                "id": f.id,
                "journey_id": f.journey_id,
                "failure_code": f.failure_code,
                "failure_detail": f.failure_detail,
                "step": f.step,
                "evidence": f.evidence_json,
                "created_at": f.created_at.isoformat() if f.created_at else None,
            }
            for f in failures
        ]
    }


@router.post("/optimization/analyze")
async def analyze_failures(body: AnalyzeRequest, db: AsyncSession = Depends(get_db)):
    """Generate ranked optimization recommendations for a benchmark run."""
    agent = OptimizationAgent(db)
    recs = await agent.generate_recommendations(body.benchmark_run_id)
    persisted = await agent.persist_recommendations(body.benchmark_run_id, recs)
    await db.commit()
    return {
        "benchmark_run_id": body.benchmark_run_id,
        "recommendations": [
            {
                "id": opt.id,
                "failure_code": opt.failure_code,
                "frequency": opt.frequency,
                "impact_score": float(opt.impact_score or 0),
                "recommendation": opt.recommendation,
                "fix_type": opt.fix_type,
            }
            for opt in persisted
        ],
    }


@router.post("/optimization/apply/{optimization_id}")
async def apply_optimization(optimization_id: str, db: AsyncSession = Depends(get_db)):
    """Mark an optimization as applied."""
    opt = await db.get(Optimization, optimization_id)
    if not opt:
        raise HTTPException(404, "Optimization not found")
    from datetime import datetime, timezone
    from sqlalchemy import update
    await db.execute(
        update(Optimization)
        .where(Optimization.id == optimization_id)
        .values(applied=True, applied_at=datetime.now(timezone.utc))
    )
    await db.commit()
    return {"optimization_id": optimization_id, "applied": True}


@router.get("/optimization/promote")
async def evaluate_promotion(
    baseline_run_id: str,
    candidate_run_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Evaluate Candidate Promotion Gate: S_candidate vs S_baseline."""
    gate = CandidatePromotionGate(db)
    decision = await gate.evaluate(baseline_run_id, candidate_run_id)
    return {
        "decision": decision.decision,
        "s_baseline": decision.s_baseline,
        "s_candidate": decision.s_candidate,
        "delta": decision.delta,
        "reason": decision.reason,
        "safety_passed": decision.safety_passed,
        "conversion_passed": decision.conversion_passed,
        "gate_details": decision.gate_details,
    }


@router.get("/metrics/dashboard")
async def get_dashboard_metrics(
    merchant_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """Aggregated dashboard metrics for the frontend."""
    # Latest benchmark run
    latest_run_result = await db.execute(
        select(BenchmarkRun).order_by(BenchmarkRun.created_at.desc()).limit(1)
    )
    latest_run = latest_run_result.scalar_one_or_none()

    # Count journeys
    from app.models import Journey
    stmt = select(func.count(Journey.id))
    if merchant_id:
        stmt = stmt.where(Journey.merchant_id == merchant_id)
    total_journeys = (await db.execute(stmt)).scalar() or 0

    success_stmt = select(func.count(Journey.id)).where(Journey.result == "SUCCESS")
    if merchant_id:
        success_stmt = success_stmt.where(Journey.merchant_id == merchant_id)
    successful_journeys = (await db.execute(success_stmt)).scalar() or 0

    # Failure distribution
    failure_dist = {}
    if latest_run and latest_run.metrics_json:
        failure_dist = latest_run.metrics_json.get("failure_distribution", {})

    return {
        "latest_benchmark": {
            "run_id": latest_run.id if latest_run else None,
            "conversion_rate": float(latest_run.conversion_rate or 0) if latest_run else 0,
            "total_cases": latest_run.total_cases if latest_run else 0,
            "successes": latest_run.successes if latest_run else 0,
            "failures": latest_run.failures if latest_run else 0,
            "agentready_score": latest_run.metrics_json.get("agentready_score", 0) if latest_run and latest_run.metrics_json else 0,
            "failure_distribution": failure_dist,
            # 3D benchmark dimensions (CTO #26)
            "safety_violations": latest_run.safety_violations if latest_run else 0,
            "unauthorized_payments": latest_run.unauthorized_payments if latest_run else 0,
            "duplicate_payments": latest_run.duplicate_payments if latest_run else 0,
            "recovered_count": latest_run.recovered_count if latest_run else 0,
            "safe_blocks": latest_run.safe_blocks if latest_run else 0,
            # GMV from actual benchmark amounts (CTO #10)
            "total_gmv_minor": latest_run.total_gmv_minor if latest_run else 0,
            "recovered_gmv_minor": latest_run.recovered_gmv_minor if latest_run else 0,
            "gmv_at_risk_minor": latest_run.gmv_at_risk_minor if latest_run else 0,
            # Derived rates
            "safety_interception_rate": latest_run.metrics_json.get("safety_interception_rate", 1.0) if latest_run and latest_run.metrics_json else 1.0,
            "recovery_rate": latest_run.metrics_json.get("recovery_rate", 0) if latest_run and latest_run.metrics_json else 0,
            # Versioning (CTO #22)
            "dataset_version": latest_run.dataset_version if latest_run else "v1.0",
            "merchant_catalog_version": latest_run.merchant_catalog_version if latest_run else None,
        },
        "journeys": {
            "total": total_journeys,
            "successful": successful_journeys,
            "conversion_rate": round(successful_journeys / total_journeys, 4) if total_journeys > 0 else 0,
        },
    }
