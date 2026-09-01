"""
Buyer Agent API Router
POST /api/v1/buyer/parse-intent  — NL text → structured BuyerIntent (Pydantic-validated)
GET  /api/v1/buyer/rescue-actions — Available rescue actions for a failed journey
"""

import logging
import re
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.buyer.state import BuyerConstraints, BuyerIntent

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/buyer", tags=["Buyer Agent"])


class ParseIntentRequest(BaseModel):
    text: str
    merchant_currency: str = "INR"


class ParseIntentResponse(BaseModel):
    intent: Optional[BuyerIntent]
    clarifications_needed: list[str]
    confidence: float
    raw_text: str


# ─── NL Intent Parser ─────────────────────────────────────────────

_CATEGORY_MAP = {
    "shoe": "running_shoes", "shoes": "running_shoes",
    "running shoe": "running_shoes", "running shoes": "running_shoes",
    "sneaker": "running_shoes", "sneakers": "running_shoes",
    "trainer": "running_shoes", "trainers": "running_shoes",
    "watch": "accessories", "watches": "accessories",
    "gps watch": "accessories", "sports watch": "accessories",
    "tshirt": "apparel", "t-shirt": "apparel", "jersey": "apparel",
    "shorts": "apparel", "jacket": "apparel",
}

_GOAL_MAP = {
    "running_shoes": "buy_running_shoes",
    "accessories": "buy_sports_watch",
    "apparel": "buy_apparel",
}

_COLOR_WORDS = {"black", "white", "red", "blue", "green", "pink", "yellow",
                "grey", "gray", "orange", "purple", "navy", "neon", "brown"}

_BUDGET_PATTERNS = [
    r"under\s+[₹rs\.]?\s*(\d[\d,]*)",
    r"below\s+[₹rs\.]?\s*(\d[\d,]*)",
    r"less\s+than\s+[₹rs\.]?\s*(\d[\d,]*)",
    r"max(?:imum)?\s+[₹rs\.]?\s*(\d[\d,]*)",
    r"budget\s+(?:of\s+)?[₹rs\.]?\s*(\d[\d,]*)",
    r"upto\s+[₹rs\.]?\s*(\d[\d,]*)",
    r"up\s+to\s+[₹rs\.]?\s*(\d[\d,]*)",
    r"[₹rs\.]\s*(\d[\d,]+)",
    r"(\d[\d,]+)\s*(?:rupees|inr)",
]

_SIZE_PATTERN = r"size\s+(\d+(?:\.\d+)?)|(?:^|\s)(\d{1,2})\s+(?:size|uk|us)"
_QTY_PATTERN = r"(\d+)\s*(?:pair|pairs|unit|units|piece|pieces|pcs|qty|quantity)"


def _parse_budget(text: str) -> Optional[int]:
    """Extract budget in minor units (paise) from NL text."""
    t = text.lower()
    for pattern in _BUDGET_PATTERNS:
        m = re.search(pattern, t)
        if m:
            raw = m.group(1).replace(",", "")
            try:
                rupees = int(raw)
                return rupees * 100  # convert to paise
            except ValueError:
                continue
    return None


def _parse_size(text: str) -> Optional[str]:
    m = re.search(_SIZE_PATTERN, text.lower())
    if m:
        return (m.group(1) or m.group(2)).strip()
    return None


def _parse_color(text: str) -> Optional[str]:
    t = text.lower()
    for color in _COLOR_WORDS:
        if re.search(r'\b' + color + r'\b', t):
            return color
    return None


def _parse_quantity(text: str) -> int:
    m = re.search(_QTY_PATTERN, text.lower())
    if m:
        return min(int(m.group(1)), 10)  # cap at 10 for safety
    return 1


def _parse_category(text: str) -> Optional[str]:
    t = text.lower()
    for keyword, category in sorted(_CATEGORY_MAP.items(), key=lambda x: -len(x[0])):
        if keyword in t:
            return category
    return None


def parse_nl_intent(text: str) -> ParseIntentResponse:
    """
    Deterministic rule-based NL parser.
    Returns structured BuyerIntent + list of clarification questions for missing fields.
    """
    clarifications = []

    category = _parse_category(text)
    if not category:
        clarifications.append("What type of product are you looking for? (e.g. running shoes, watch, apparel)")
        return ParseIntentResponse(
            intent=None,
            clarifications_needed=clarifications,
            confidence=0.2,
            raw_text=text,
        )

    goal = _GOAL_MAP.get(category, "buy_product")
    budget = _parse_budget(text)
    size = _parse_size(text)
    color = _parse_color(text)
    quantity = _parse_quantity(text)

    # Collect clarifications for missing critical fields
    if not budget:
        clarifications.append("What is your maximum budget? (e.g. under ₹6,000)")
    if not size and category == "running_shoes":
        clarifications.append("What shoe size do you need? (e.g. size 9)")

    # Compute confidence: 1.0 = all fields present, 0.5 = budget missing
    fields_present = sum([
        bool(category), bool(budget), bool(size), bool(color),
    ])
    confidence = round(fields_present / 4, 2)

    constraints = BuyerConstraints(
        category=category,
        budget_max=budget,
        size=size,
        color=color,
        quantity=quantity,
    )

    intent = BuyerIntent(goal=goal, constraints=constraints)

    return ParseIntentResponse(
        intent=intent,
        clarifications_needed=clarifications,
        confidence=confidence,
        raw_text=text,
    )


# ─── Endpoints ────────────────────────────────────────────────────

@router.post("/parse-intent", response_model=ParseIntentResponse)
async def parse_buyer_intent(body: ParseIntentRequest):
    """
    Parse natural-language buyer intent into a structured BuyerIntent object.
    Returns the parsed intent + a list of clarification questions if required fields are missing.
    The frontend should not proceed to execution until clarifications_needed is empty.
    """
    if not body.text or len(body.text.strip()) < 5:
        raise HTTPException(400, "Intent text too short. Please describe what you want to buy.")

    if len(body.text) > 500:
        raise HTTPException(400, "Intent text too long (max 500 chars).")

    result = parse_nl_intent(body.text.strip())
    logger.info(
        "buyer_intent_parsed confidence=%.2f clarifications=%d",
        result.confidence, len(result.clarifications_needed),
    )
    return result


@router.get("/rescue-actions")
async def get_rescue_actions():
    """
    Return the allowed Safe Commerce Rescue actions.
    Merchant policy controls which are enabled.
    """
    return {
        "rescue_actions": [
            {
                "code": "SEARCH_ALTERNATIVE",
                "label": "Search for alternatives",
                "description": "Find substitute products that match buyer constraints",
                "policy_controlled": False,
                "enabled": True,
            },
            {
                "code": "SUBSTITUTE_PRODUCT",
                "label": "Offer substitute product",
                "description": "Propose a different variant within constraints",
                "policy_controlled": True,
                "enabled": True,
            },
            {
                "code": "REFRESH_INVENTORY",
                "label": "Re-check inventory",
                "description": "Re-query live inventory before declaring OOS",
                "policy_controlled": False,
                "enabled": True,
            },
            {
                "code": "REFRESH_PRICE",
                "label": "Re-check pricing",
                "description": "Re-fetch live price from checkout engine",
                "policy_controlled": False,
                "enabled": True,
            },
            {
                "code": "OFFER_ALLOWED_BUNDLE",
                "label": "Offer allowed bundle",
                "description": "Suggest merchant-approved bundle if available",
                "policy_controlled": True,
                "enabled": False,
            },
            {
                "code": "REQUEST_CONFIRMATION",
                "label": "Request buyer confirmation",
                "description": "Pause and ask buyer to confirm before proceeding",
                "policy_controlled": False,
                "enabled": True,
            },
            {
                "code": "ESCALATE",
                "label": "Escalate to merchant",
                "description": "Hand off to merchant support when rescue fails",
                "policy_controlled": False,
                "enabled": True,
            },
            {
                "code": "STOP",
                "label": "Stop journey",
                "description": "Abort safely and log failure for analysis",
                "policy_controlled": False,
                "enabled": True,
            },
        ]
    }
