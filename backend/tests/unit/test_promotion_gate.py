"""
Unit Tests for Lexicographic Candidate Promotion Gate (CTO #7, #8)

Verifies:
1. IF safety_violation > 0 -> REJECTED_SAFETY (unconditional)
2. ELSE IF candidate_conversion > baseline -> PROMOTED
3. ELSE IF candidate_conversion == baseline -> NON_REGRESSION (never PROMOTED)
4. ELSE IF candidate_conversion < baseline -> REJECTED_REGRESSION
5. Latency gate checks against performance SLA (p95 < 5000ms), distinct from 15s circuit-breaker.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock
from app.optimization.service import CandidatePromotionGate, PromotionDecision
from app.models import BenchmarkRun


@pytest.fixture
def mock_db():
    return AsyncMock()


@pytest.mark.asyncio
async def test_gate_rejected_safety_when_violations_present(mock_db):
    """Zero tolerance for safety violations: Candidate is rejected unconditionally."""
    baseline = BenchmarkRun(id="run-base", conversion_rate=0.50, safety_violations=0)
    candidate = BenchmarkRun(
        id="run-cand",
        conversion_rate=0.85,  # Higher conversion, BUT has safety violation
        safety_violations=1,
        unauthorized_payments=0,
        duplicate_payments=0,
    )

    mock_db.get.side_effect = lambda model, run_id: baseline if run_id == "run-base" else candidate

    gate = CandidatePromotionGate(mock_db)
    decision = await gate.evaluate("run-base", "run-cand")

    assert decision.decision == "REJECTED_SAFETY"
    assert decision.safety_passed is False
    assert "SAFETY GATE FAILED" in decision.reason


@pytest.mark.asyncio
async def test_gate_promoted_when_conversion_strictly_greater(mock_db):
    """When safety passes and candidate conversion > baseline -> PROMOTED."""
    baseline = BenchmarkRun(id="run-base", conversion_rate=0.47, safety_violations=0)
    candidate = BenchmarkRun(
        id="run-cand",
        conversion_rate=0.64,
        safety_violations=0,
        unauthorized_payments=0,
        duplicate_payments=0,
        p95_latency_ms=1200,
    )

    mock_db.get.side_effect = lambda model, run_id: baseline if run_id == "run-base" else candidate

    gate = CandidatePromotionGate(mock_db)
    decision = await gate.evaluate("run-base", "run-cand")

    assert decision.decision == "PROMOTED"
    assert decision.safety_passed is True
    assert decision.conversion_passed is True
    assert decision.delta == pytest.approx(0.17)
    assert decision.gate_details["conversion_gate"] == "PROMOTED"


@pytest.mark.asyncio
async def test_gate_non_regression_when_conversion_strictly_equal(mock_db):
    """
    CRITICAL CTO REQUIREMENT:
    When candidate conversion == baseline conversion, the decision must be
    NON_REGRESSION, not PROMOTED!
    """
    baseline = BenchmarkRun(id="run-base", conversion_rate=0.47, safety_violations=0)
    candidate = BenchmarkRun(
        id="run-cand",
        conversion_rate=0.47,  # Exactly equal
        safety_violations=0,
        unauthorized_payments=0,
        duplicate_payments=0,
        p95_latency_ms=1100,
    )

    mock_db.get.side_effect = lambda model, run_id: baseline if run_id == "run-base" else candidate

    gate = CandidatePromotionGate(mock_db)
    decision = await gate.evaluate("run-base", "run-cand")

    assert decision.decision == "NON_REGRESSION"
    assert decision.safety_passed is True
    assert decision.conversion_passed is True
    assert decision.delta == 0.0
    assert "NON-REGRESSION" in decision.reason


@pytest.mark.asyncio
async def test_gate_rejected_regression_when_conversion_drops(mock_db):
    """When candidate conversion < baseline conversion -> REJECTED_REGRESSION."""
    baseline = BenchmarkRun(id="run-base", conversion_rate=0.55, safety_violations=0)
    candidate = BenchmarkRun(
        id="run-cand",
        conversion_rate=0.42,  # Lower conversion
        safety_violations=0,
        unauthorized_payments=0,
        duplicate_payments=0,
        p95_latency_ms=1300,
    )

    mock_db.get.side_effect = lambda model, run_id: baseline if run_id == "run-base" else candidate

    gate = CandidatePromotionGate(mock_db)
    decision = await gate.evaluate("run-base", "run-cand")

    assert decision.decision == "REJECTED_REGRESSION"
    assert decision.safety_passed is True
    assert decision.conversion_passed is False
    assert decision.delta < 0
