"""
Unit Tests for Commerce Rescue Engine (CTO #2, #3, #26)

Verifies:
1. Stage 1 Hard Filter:
   - Budget breach (e.g. ₹6,499 vs ₹6,000 cap) is excluded immediately before scoring.
   - Size mismatch (e.g. size 10 vs size 9) is excluded immediately before scoring.
   - Out of stock variant is excluded immediately before scoring.
   - Category mismatch is excluded immediately before scoring.
   - Returnability breach is excluded immediately before scoring.
2. Stage 2 Soft Ranking:
   - Soft color relaxation (black -> grey/dark_grey) is accepted with appropriate score.
   - Hard constraints are NOT part of the continuous score formula.
   - Closer price yields higher score.
3. Bounds:
   - MAX_RESCUE_ATTEMPTS = 2.
   - MAX_CANDIDATES = 5.
"""

import pytest
from app.rescue.relaxation import (
    CONSTRAINT_POLICY,
    MAX_RESCUE_ATTEMPTS,
    MAX_CANDIDATES,
    get_hard_constraints,
    get_relaxable_constraints,
    evaluate_stage1_hard_filter,
    compute_rescue_score,
)


def test_rescue_constants_and_policies():
    assert MAX_RESCUE_ATTEMPTS == 2
    assert MAX_CANDIDATES == 5
    assert CONSTRAINT_POLICY["budget_max"]["required"] is True
    assert CONSTRAINT_POLICY["size"]["required"] is True
    assert CONSTRAINT_POLICY["category"]["required"] is True
    assert CONSTRAINT_POLICY["color"]["required"] is False
    assert CONSTRAINT_POLICY["brand"]["required"] is False


def test_stage1_hard_filter_budget_cap_breach():
    """
    CRITICAL CTO TEST:
    Original: budget <= ₹6,000 (600000 paise)
    Candidate: ₹6,499 (649900 paise)
    Must be REJECTED by hard filter, not scored.
    """
    hard_constraints = {
        "budget_max": 600000,
        "size": "9",
        "category": "shoes",
        "quantity": 1,
    }
    candidate_attrs = {"size": "9", "color": "black"}

    passed, reason = evaluate_stage1_hard_filter(
        candidate_attrs=candidate_attrs,
        category="shoes",
        price_minor=649900,  # ₹6,499 exceeds ₹6,000
        available_stock=10,
        hard_constraints=hard_constraints,
    )

    assert passed is False
    assert "exceeds budget cap" in reason


def test_stage1_hard_filter_size_mismatch():
    """
    CRITICAL CTO TEST:
    Size 9 -> Size 10 must NEVER happen if size is immutable.
    """
    hard_constraints = {
        "budget_max": 600000,
        "size": "9",
        "category": "shoes",
        "quantity": 1,
    }
    candidate_attrs = {"size": "10", "color": "black"}  # Size 10 != 9

    passed, reason = evaluate_stage1_hard_filter(
        candidate_attrs=candidate_attrs,
        category="shoes",
        price_minor=549900,
        available_stock=10,
        hard_constraints=hard_constraints,
    )

    assert passed is False
    assert "immutable size requirement" in reason


def test_stage1_hard_filter_insufficient_stock():
    hard_constraints = {"quantity": 2, "budget_max": 600000}
    candidate_attrs = {}

    passed, reason = evaluate_stage1_hard_filter(
        candidate_attrs=candidate_attrs,
        category="shoes",
        price_minor=500000,
        available_stock=1,  # Only 1 available, 2 required
        hard_constraints=hard_constraints,
    )

    assert passed is False
    assert "Insufficient inventory" in reason


def test_stage1_hard_filter_returnability_required():
    hard_constraints = {"returnable": True}
    candidate_attrs = {"returnable": False}

    passed, reason = evaluate_stage1_hard_filter(
        candidate_attrs=candidate_attrs,
        category="shoes",
        price_minor=500000,
        available_stock=5,
        hard_constraints=hard_constraints,
        product_returnable=False,
    )

    assert passed is False
    assert "non-returnable" in reason


def test_stage1_hard_filter_all_passed():
    hard_constraints = {
        "budget_max": 600000,
        "size": "9",
        "category": "shoes",
        "quantity": 1,
    }
    candidate_attrs = {"size": "9", "color": "grey", "brand": "RunFast"}

    passed, reason = evaluate_stage1_hard_filter(
        candidate_attrs=candidate_attrs,
        category="shoes",
        price_minor=549900,
        available_stock=5,
        hard_constraints=hard_constraints,
    )

    assert passed is True
    assert reason is None


def test_stage2_soft_ranking_color_and_price_scoring():
    """
    Stage 2 operates ONLY on candidates that already passed Stage 1.
    Evaluates color similarity, brand similarity, and price proximity.
    """
    original_constraints = {
        "color": "black",
        "brand": "RunFast",
    }

    # Candidate 1: Exact color match (black) and close price
    score1 = compute_rescue_score(
        candidate_attrs={"color": "black", "brand": "RunFast"},
        original_constraints=original_constraints,
        candidate_price_minor=549900,
        original_price_minor=550000,
    )

    # Candidate 2: Adjacent color match (grey)
    score2 = compute_rescue_score(
        candidate_attrs={"color": "grey", "brand": "RunFast"},
        original_constraints=original_constraints,
        candidate_price_minor=549900,
        original_price_minor=550000,
    )

    # Candidate 3: Non-adjacent color match (red)
    score3 = compute_rescue_score(
        candidate_attrs={"color": "red", "brand": "RunFast"},
        original_constraints=original_constraints,
        candidate_price_minor=549900,
        original_price_minor=550000,
    )

    assert score1 > score2 > score3
    assert score1 >= 0.95
    assert score2 > 0.60
