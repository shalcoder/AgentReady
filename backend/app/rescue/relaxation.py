"""
Constraint Relaxation Policy Engine (CTO #5, #6)

Defines which buyer constraints are required (immutable) vs relaxable,
and the rescue objective function for ranking alternative candidates.

INVARIANT: Budget and size are NEVER relaxed. Color/brand may be relaxed.
"""

from typing import Any


# ── Constraint relaxation policy ──────────────────────────────────
# required=True, relaxation="none"  → hard constraint, never relaxed
# required=False, relaxation="adjacent" → relaxed to similar values
# required=False, relaxation="any" → relaxed to any value

CONSTRAINT_POLICY: dict[str, dict[str, Any]] = {
    "budget_max":  {"required": True,  "relaxation": "none"},
    "budget_min":  {"required": True,  "relaxation": "none"},
    "size":        {"required": True,  "relaxation": "none"},
    "quantity":    {"required": True,  "relaxation": "none"},
    "category":    {"required": True,  "relaxation": "none"},
    "color":       {"required": False, "relaxation": "adjacent"},
    "brand":       {"required": False, "relaxation": "any"},
    "gender":      {"required": True,  "relaxation": "none"},
    "returnable":  {"required": False, "relaxation": "any"},
    "material":    {"required": False, "relaxation": "any"},
}

# ── Rescue bounds (CTO #7) ────────────────────────────────────────
MAX_RESCUE_ATTEMPTS = 2
MAX_CANDIDATES = 5

# ── Allowed rescue actions ────────────────────────────────────────
ALLOWED_RESCUE_ACTIONS = [
    "SEARCH_ALTERNATIVE",
    "REFRESH_INVENTORY",
    "REFRESH_PRICE",
    "SUBSTITUTE",
    "REQUEST_CONFIRMATION",
    "ESCALATE",
    "STOP",
]

FORBIDDEN_RESCUE_ACTIONS = [
    "CHANGE_PRICE",
    "OVERRIDE_POLICY",
    "CREATE_UNAUTHORIZED_DISCOUNT",
    "OVERRIDE_SPENDING_LIMIT",
    "BYPASS_GOVERNANCE",
]

# ── Color adjacency map for "adjacent" relaxation ─────────────────
COLOR_ADJACENCY: dict[str, list[str]] = {
    "black": ["grey", "dark_grey"],
    "white": ["cream", "off_white"],
    "blue": ["navy", "light_blue"],
    "red": ["orange", "maroon"],
    "pink": ["rose", "light_pink"],
    "green": ["olive", "dark_green"],
    "grey": ["black", "silver"],
}


def get_hard_constraints(constraints: dict) -> dict:
    """Extract only hard (non-relaxable) constraints."""
    hard = {}
    for key, value in constraints.items():
        policy = CONSTRAINT_POLICY.get(key, {"required": True, "relaxation": "none"})
        if policy["required"] or policy["relaxation"] == "none":
            hard[key] = value
    return hard


def get_relaxable_constraints(constraints: dict) -> dict:
    """Extract soft (relaxable) constraints."""
    soft = {}
    for key, value in constraints.items():
        policy = CONSTRAINT_POLICY.get(key, {"required": True, "relaxation": "none"})
        if not policy["required"] and policy["relaxation"] != "none":
            soft[key] = {"value": value, "relaxation": policy["relaxation"]}
    return soft


def compute_rescue_score(
    candidate_attrs: dict,
    original_constraints: dict,
    candidate_price_minor: int,
    original_price_minor: int,
) -> float:
    """
    Rescue objective function (CTO #6).

    rescue_score = constraint_match + price_similarity + attribute_similarity

    Hard constraints are binary filters (evaluated before this function).
    This function scores only soft/preference dimensions.

    Returns: float between 0.0 and 1.0
    """
    score = 0.0
    max_score = 0.0

    # 1. Color match (0.3 weight)
    max_score += 0.3
    orig_color = original_constraints.get("color")
    cand_color = candidate_attrs.get("color")
    if orig_color and cand_color:
        if cand_color == orig_color:
            score += 0.3
        elif cand_color in COLOR_ADJACENCY.get(orig_color, []):
            score += 0.15  # adjacent color partial match

    # 2. Brand match (0.2 weight)
    max_score += 0.2
    orig_brand = original_constraints.get("brand")
    cand_brand = candidate_attrs.get("brand")
    if orig_brand and cand_brand:
        if cand_brand == orig_brand:
            score += 0.2

    # 3. Price similarity (0.3 weight) — closer price = higher score
    max_score += 0.3
    if original_price_minor > 0:
        price_ratio = min(candidate_price_minor, original_price_minor) / max(candidate_price_minor, original_price_minor)
        score += 0.3 * price_ratio

    # 4. Category match (0.2 weight)
    max_score += 0.2
    orig_cat = original_constraints.get("category")
    cand_cat = candidate_attrs.get("category")
    if orig_cat and cand_cat:
        if cand_cat == orig_cat:
            score += 0.2

    return round(score / max_score if max_score > 0 else 0.0, 3)
