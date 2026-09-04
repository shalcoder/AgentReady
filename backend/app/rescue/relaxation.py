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


def evaluate_stage1_hard_filter(
    candidate_attrs: dict,
    category: str,
    price_minor: int,
    available_stock: int,
    hard_constraints: dict,
    product_delivery_days: int | None = None,
    product_returnable: bool | None = None,
) -> tuple[bool, str | None]:
    """
    Stage 1 — Hard Filter (CTO #3).
    A candidate failing ANY immutable constraint is removed before scoring.
    
    Hard constraints checked:
    - budget_max (price_minor <= budget_max)
    - budget_min (price_minor >= budget_min)
    - size (exact match)
    - quantity (available_stock >= quantity)
    - category (exact match)
    - gender (exact match or unisex)
    - returnable (if true required, candidate must be returnable)
    - delivery_max_days (delivery days <= max required)

    Returns:
        (True, None) if all hard constraints are satisfied.
        (False, failure_reason) if any immutable constraint is violated.
    """
    # 1. Budget Cap check (immutable)
    if "budget_max" in hard_constraints:
        budget_max = hard_constraints["budget_max"]
        if price_minor > budget_max:
            return False, f"Price ₹{price_minor / 100:.2f} exceeds budget cap ₹{budget_max / 100:.2f}"

    if "budget_min" in hard_constraints:
        budget_min = hard_constraints["budget_min"]
        if price_minor < budget_min:
            return False, f"Price ₹{price_minor / 100:.2f} below minimum budget ₹{budget_min / 100:.2f}"

    # 2. Size check (immutable)
    if "size" in hard_constraints:
        required_size = str(hard_constraints["size"])
        cand_size = str(candidate_attrs.get("size", ""))
        if cand_size != required_size:
            return False, f"Size '{cand_size}' does not match immutable size requirement '{required_size}'"

    # 3. Category check (immutable)
    if "category" in hard_constraints:
        required_cat = hard_constraints["category"].lower()
        if category.lower() != required_cat:
            return False, f"Category '{category}' does not match immutable category '{required_cat}'"

    # 4. Inventory availability check (immutable)
    required_qty = hard_constraints.get("quantity", 1)
    if available_stock < required_qty:
        return False, f"Insufficient inventory: {available_stock} available, {required_qty} required"

    # 5. Gender check (immutable)
    if "gender" in hard_constraints:
        req_gender = hard_constraints["gender"]
        cand_gender = candidate_attrs.get("gender")
        if cand_gender not in (req_gender, "U", "unisex"):
            return False, f"Gender '{cand_gender}' incompatible with requirement '{req_gender}'"

    # 6. Returnability check (if required)
    if hard_constraints.get("returnable") is True:
        cand_returnable = product_returnable if product_returnable is not None else candidate_attrs.get("returnable", True)
        if not cand_returnable:
            return False, "Product is non-returnable but returnability is required"

    # 7. Delivery days check (if specified)
    if "delivery_max_days" in hard_constraints and product_delivery_days is not None:
        max_days = hard_constraints["delivery_max_days"]
        if product_delivery_days > max_days:
            return False, f"Delivery SLA {product_delivery_days} days exceeds required max {max_days} days"

    return True, None


def compute_rescue_score(
    candidate_attrs: dict,
    original_constraints: dict,
    candidate_price_minor: int,
    original_price_minor: int,
) -> float:
    """
    Stage 2 — Soft Ranking Objective Function (CTO #3).
    
    IMPORTANT: Hard constraints (budget, size, category, quantity) MUST NOT be
    included in this continuous score. This function scores ONLY soft/preference
    dimensions for candidates that have ALREADY passed the Stage 1 Hard Filter.
    
    Dimensions:
    - Color similarity: weight 0.35 (exact = 0.35, adjacent = 0.175)
    - Brand similarity: weight 0.25 (exact = 0.25)
    - Price proximity:  weight 0.40 (ratio min(p1,p2) / max(p1,p2))

    Returns: float between 0.0 and 1.0
    """
    score = 0.0
    max_score = 0.0

    # 1. Color similarity (0.35 weight)
    orig_color = original_constraints.get("color")
    if orig_color:
        max_score += 0.35
        cand_color = candidate_attrs.get("color", "").lower()
        orig_color_clean = orig_color.lower()
        if cand_color == orig_color_clean:
            score += 0.35
        elif cand_color in COLOR_ADJACENCY.get(orig_color_clean, []):
            score += 0.175  # adjacent color partial match

    # 2. Brand similarity (0.25 weight)
    orig_brand = original_constraints.get("brand")
    if orig_brand:
        max_score += 0.25
        cand_brand = candidate_attrs.get("brand", "").lower()
        if cand_brand == orig_brand.lower():
            score += 0.25

    # 3. Price proximity (0.40 weight) — closer to target price gets higher score
    if original_price_minor > 0 and candidate_price_minor > 0:
        max_score += 0.40
        price_ratio = min(candidate_price_minor, original_price_minor) / max(candidate_price_minor, original_price_minor)
        score += 0.40 * price_ratio

    if max_score == 0.0:
        return 1.0  # If no soft preferences were given, any candidate passing Stage 1 is fully acceptable

    return round(score / max_score, 3)

