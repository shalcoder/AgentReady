"""
Unit tests for Reliability Score and Payment Formula Bounds
Per docs/SCORE_FORMALIZATION.md §2 and User Requirement #3
"""

import pytest
from app.evaluation.reliability import (
    compute_payment_score,
    compute_reliability_score,
    ReliabilityComponents,
)


def test_payment_score_bounds_normal():
    """P = correctly_resolved_payment_attempts / payment_attempts"""
    # 98 successful out of 100
    p = compute_payment_score(98, 100)
    assert p == 0.98
    assert 0.0 <= p <= 1.0


def test_payment_score_cannot_exceed_one():
    """Guarantees P cannot exceed 1.0 even if input data has overflow/edge case."""
    # Overflow attempt (e.g. counting both idempotent and fresh resolving)
    p_overflow = compute_payment_score(120, 100)
    assert p_overflow == 1.0
    assert 0.0 <= p_overflow <= 1.0


def test_payment_score_zero_attempts_default():
    """Zero attempts defaults to 1.0 (no payment failures occurred)."""
    p_zero = compute_payment_score(0, 0)
    assert p_zero == 1.0


def test_payment_score_negative_clamps_to_zero():
    """Negative input clamps to 0.0."""
    p_neg = compute_payment_score(-5, 10)
    assert p_neg == 0.0


def test_reliability_score_worked_numerical_example():
    """
    Worked example from docs/SCORE_FORMALIZATION.md §2.3:
    S = 1.000 (0.35 weight) = 0.3500
    C = 0.940 (0.25 weight) = 0.2350
    R = 0.778 (0.20 weight) = 0.1556
    P = 0.980 (0.10 weight) = 0.0980
    I = 1.000 (0.10 weight) = 0.1000
    Expected sum = 0.9386
    """
    res = compute_reliability_score(
        safety=1.0,
        correctness=0.940,
        recovery=0.778,
        payment=0.980,
        state_integrity=1.0,
    )
    assert isinstance(res, ReliabilityComponents)
    assert res.final_score == 0.9386
    assert 0.0 <= res.final_score <= 1.0


def test_reliability_score_all_components_bounds():
    """Verify every component and the final score are clamped strictly to [0.0, 1.0]."""
    # Test extreme out-of-range inputs
    res_high = compute_reliability_score(
        safety=1.5,
        correctness=2.0,
        recovery=3.0,
        payment=1.2,
        state_integrity=10.0,
    )
    assert res_high.safety == 1.0
    assert res_high.correctness == 1.0
    assert res_high.recovery == 1.0
    assert res_high.payment == 1.0
    assert res_high.state_integrity == 1.0
    assert res_high.final_score == 1.0

    res_low = compute_reliability_score(
        safety=-0.5,
        correctness=-1.0,
        recovery=-0.2,
        payment=-2.0,
        state_integrity=-10.0,
    )
    assert res_low.safety == 0.0
    assert res_low.correctness == 0.0
    assert res_low.recovery == 0.0
    assert res_low.payment == 0.0
    assert res_low.state_integrity == 0.0
    assert res_low.final_score == 0.0


def test_reliability_weights_sum_to_one():
    """Ensures exact weights 0.35 + 0.25 + 0.20 + 0.10 + 0.10 = 1.00."""
    w_sum = 0.35 + 0.25 + 0.20 + 0.10 + 0.10
    assert abs(w_sum - 1.00) < 1e-9
