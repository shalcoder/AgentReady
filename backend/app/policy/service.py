"""
Policy Service — Merchant Policy Validation.
Validates order proposals against merchant's active policy version.
"""

import logging
from dataclasses import dataclass
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Policy

logger = logging.getLogger(__name__)


@dataclass
class PolicyDecision:
    result: str  # "ALLOW" | "DENY"
    errors: list[str]


class PolicyService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_active(self, merchant_id: str) -> Optional[Policy]:
        """Returns the currently active policy version for a merchant."""
        result = await self.db.execute(
            select(Policy)
            .where(Policy.merchant_id == merchant_id, Policy.is_active == True)
            .order_by(Policy.version.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    def validate(
        self,
        policy: Policy,
        total_amount_minor: int,
        buyer_type: str,
        discount_minor: int = 0,
        unit_price_minor: int = 0,
        quantity: int = 1,
    ) -> PolicyDecision:
        """
        Validate an order proposal against a merchant policy.
        Returns PolicyDecision with result=ALLOW or DENY and list of errors.
        """
        errors: list[str] = []

        if total_amount_minor > policy.max_order_value_minor:
            errors.append("EXCEEDS_MAX_ORDER_VALUE")
        if total_amount_minor < policy.min_order_value_minor:
            errors.append("BELOW_MIN_ORDER_VALUE")
        if buyer_type not in (policy.allowed_buyer_types or ["individual"]):
            errors.append("BUYER_TYPE_NOT_ALLOWED")
        if discount_minor > 0 and unit_price_minor > 0 and quantity > 0:
            max_discount = (policy.max_discount_percent * unit_price_minor * quantity) // 100
            if discount_minor > max_discount:
                errors.append("DISCOUNT_EXCEEDS_POLICY")

        if errors:
            return PolicyDecision(result="DENY", errors=errors)
        return PolicyDecision(result="ALLOW", errors=[])
