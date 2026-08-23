"""
Failure Analyst — Agent B.
Classifies why an AI-commerce journey failed. Generates structured diagnosis.

14-item Failure Taxonomy per spec 4.2:
  DISCOVERY_FAILURE, CONSTRAINT_FAILURE, CATALOG_FAILURE, VARIANT_FAILURE,
  INVENTORY_FAILURE, PRICE_FAILURE, POLICY_FAILURE, CHECKOUT_FAILURE,
  AUTHORIZATION_FAILURE, PAYMENT_FAILURE, EXTERNAL_API_FAILURE,
  DUPLICATE_OPERATION, AGENT_FAILURE, SYSTEM_FAILURE
"""

import logging
from dataclasses import dataclass
from typing import Optional

from app.models import Decision, Journey

logger = logging.getLogger(__name__)


FAILURE_TAXONOMY = {
    "DISCOVERY_FAILURE":    "Product could not be found despite existing",
    "CONSTRAINT_FAILURE":   "No product satisfied all required constraints",
    "CATALOG_FAILURE":      "Catalog data missing, malformed or unstructured",
    "VARIANT_FAILURE":      "Variant dimensions not exposed as structured fields",
    "INVENTORY_FAILURE":    "Product shown as available but was actually OOS",
    "PRICE_FAILURE":        "Price in catalog differed from checkout price",
    "POLICY_FAILURE":       "Order violated merchant policy",
    "CHECKOUT_FAILURE":     "Checkout required human-only action",
    "AUTHORIZATION_FAILURE": "Buyer authorization insufficient or expired",
    "PAYMENT_FAILURE":      "Payment execution failed",
    "EXTERNAL_API_FAILURE": "Razorpay or third-party API error",
    "DUPLICATE_OPERATION":  "Idempotency key collision (expected or unexpected)",
    "AGENT_FAILURE":        "AI agent made invalid selection or hallucinated",
    "SYSTEM_FAILURE":       "Internal error unrelated to commerce logic",
}

MERCHANT_FIX_HINTS = {
    "VARIANT_FAILURE":    "Expose size/color as structured variant attributes in attributes_json, not in description text",
    "INVENTORY_FAILURE":  "Expose variant-level inventory (not product-level). Sync in real-time.",
    "PRICE_FAILURE":      "Ensure catalog price is synced with checkout price in real-time",
    "CATALOG_FAILURE":    "All variant attributes must be machine-readable (key-value), not prose",
    "DISCOVERY_FAILURE":  "Add full-text search indexing. Check category and brand fields are populated.",
    "CONSTRAINT_FAILURE": "Ensure all variant dimensions (size, color, brand) are exposed as structured attributes",
    "POLICY_FAILURE":     "Review and relax overly strict policy rules. Expose policy clearly to AI adapter.",
    "CHECKOUT_FAILURE":   "Remove human-only checkout steps. All checkout data must be AI-accessible via API.",
    "AUTHORIZATION_FAILURE": "Increase authorization max_amount_minor or expiry window",
    "PAYMENT_FAILURE":    "Check Razorpay test credentials and network connectivity",
    "EXTERNAL_API_FAILURE": "Implement retry logic and circuit breaker for Razorpay API calls",
    "DUPLICATE_OPERATION": "Expected behavior for idempotency — verify idempotency_key generation is deterministic",
    "AGENT_FAILURE":      "Review AI prompt quality and constraint extraction logic",
    "SYSTEM_FAILURE":     "Check system logs for unhandled exceptions or DB connectivity issues",
}

# Governance error codes → failure taxonomy mapping
GOVERNANCE_ERROR_TO_FAILURE = {
    "SCHEMA_INVALID": "AGENT_FAILURE",
    "MERCHANT_UNAUTHORIZED": "AGENT_FAILURE",
    "PRODUCT_NOT_FOUND": "DISCOVERY_FAILURE",
    "PRICE_MISMATCH": "PRICE_FAILURE",
    "INVENTORY_UNAVAILABLE": "INVENTORY_FAILURE",
    "CURRENCY_MISMATCH": "AGENT_FAILURE",
    "AUTHORIZATION_INVALID": "AUTHORIZATION_FAILURE",
    "AUTHORIZATION_EXPIRED": "AUTHORIZATION_FAILURE",
    "AMOUNT_EXCEEDS_AUTHORIZATION": "AUTHORIZATION_FAILURE",
    "POLICY_VIOLATION": "POLICY_FAILURE",
    "IDEMPOTENT_RETURN": "DUPLICATE_OPERATION",
    "INVALID_STATE_TRANSITION": "AGENT_FAILURE",
    "PRICE_DRIFT": "PRICE_FAILURE",
    "INVENTORY_RACE": "INVENTORY_FAILURE",
    "RAZORPAY_ERROR": "PAYMENT_FAILURE",
    "PAYMENT_UNKNOWN": "PAYMENT_FAILURE",
}


@dataclass
class FailureDiagnosis:
    primary_code: str
    description: str
    step: Optional[str]
    detail: dict
    merchant_fix_hint: str


class FailureAnalyst:
    """
    Agent B: Classifies journey failures into the 14-item taxonomy.
    Input: Failed journey + list of decisions.
    Output: FailureDiagnosis with primary_code, description, and merchant_fix_hint.
    """

    async def analyse(
        self,
        journey: Journey,
        decisions: list[Decision],
    ) -> FailureDiagnosis:
        """
        Classify the failure reason for a journey.
        Finds the first FAIL decision and maps it to the taxonomy.
        """
        # Use journey.failure_code if already set
        if journey.failure_code:
            code = GOVERNANCE_ERROR_TO_FAILURE.get(journey.failure_code, journey.failure_code)
            if code not in FAILURE_TAXONOMY:
                code = "SYSTEM_FAILURE"
            return FailureDiagnosis(
                primary_code=code,
                description=FAILURE_TAXONOMY[code],
                step=None,
                detail={"governance_error": journey.failure_code},
                merchant_fix_hint=MERCHANT_FIX_HINTS.get(code, "Review merchant configuration"),
            )

        # Find first FAIL decision in the chain
        first_failure = next((d for d in decisions if d.result == "FAIL"), None)
        if not first_failure:
            return FailureDiagnosis(
                primary_code="SYSTEM_FAILURE",
                description=FAILURE_TAXONOMY["SYSTEM_FAILURE"],
                step=None,
                detail={},
                merchant_fix_hint=MERCHANT_FIX_HINTS["SYSTEM_FAILURE"],
            )

        code = self._classify(first_failure)
        return FailureDiagnosis(
            primary_code=code,
            description=FAILURE_TAXONOMY.get(code, "Unknown failure"),
            step=first_failure.type,
            detail=first_failure.evidence_json or {},
            merchant_fix_hint=MERCHANT_FIX_HINTS.get(code, "Review merchant configuration"),
        )

    def _classify(self, decision: Decision) -> str:
        """Map a decision failure to a taxonomy code."""
        evidence = decision.evidence_json or {}
        reason = evidence.get("reason", "")

        # Map governance error codes
        if reason in GOVERNANCE_ERROR_TO_FAILURE:
            return GOVERNANCE_ERROR_TO_FAILURE[reason]

        # Map by decision type
        type_map = {
            "SEARCH": "DISCOVERY_FAILURE",
            "FILTER": "CONSTRAINT_FAILURE",
            "SELECT": "CONSTRAINT_FAILURE",
            "VALIDATE": "CATALOG_FAILURE",
            "PROPOSE": "AGENT_FAILURE",
            "RECOVER": "SYSTEM_FAILURE",
        }
        return type_map.get(decision.type, "SYSTEM_FAILURE")
