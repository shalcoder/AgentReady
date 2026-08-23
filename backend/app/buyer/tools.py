"""
Buyer Agent Tools — 9 allowed tools with permission registry.
INVARIANT: execute_payment, refund, change_price, change_inventory are FORBIDDEN.
INVARIANT: All tool outputs are validated by Pydantic before use (INVARIANT I9).

Tools:
  1. search_products
  2. get_product
  3. get_variant
  4. check_inventory
  5. get_price
  6. get_delivery
  7. get_return_policy
  8. calculate_total
  9. propose_order
"""

import logging
import uuid
from dataclasses import dataclass
from typing import Any, Optional

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Inventory, Merchant, Policy, Product, Variant

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────
# Tool Permission Registry
# INVARIANT: LLM buyer cannot call forbidden tools
# ─────────────────────────────────────────────────────────────────

ALLOWED_BUYER_TOOLS = {
    "search_products",
    "get_product",
    "get_variant",
    "check_inventory",
    "get_price",
    "get_delivery",
    "get_return_policy",
    "calculate_total",
    "propose_order",
}

FORBIDDEN_BUYER_TOOLS = {
    "execute_payment",
    "refund",
    "change_price",
    "change_inventory",
    "delete_order",
    "modify_authorization",
}


class ToolNotAllowedError(Exception):
    """Raised when buyer agent attempts to call a forbidden tool."""
    def __init__(self, tool_name: str):
        super().__init__(f"TOOL_NOT_ALLOWED: {tool_name}")
        self.tool_name = tool_name


def check_tool_permission(tool_name: str) -> None:
    """Raise ToolNotAllowedError if tool is not in buyer's permission set."""
    if tool_name in FORBIDDEN_BUYER_TOOLS:
        raise ToolNotAllowedError(tool_name)
    if tool_name not in ALLOWED_BUYER_TOOLS:
        raise ToolNotAllowedError(f"{tool_name} (unknown tool)")


# ─────────────────────────────────────────────────────────────────
# Tool Output Schemas (validated by Pydantic before use — INVARIANT I9)
# ─────────────────────────────────────────────────────────────────

class ProductSearchResult(BaseModel):
    variant_id: str
    product_id: str
    product_name: str
    sku: str
    price_minor: int
    currency: str
    attributes: dict
    brand: Optional[str]
    category: Optional[str]
    available_stock: int
    return_allowed: bool
    return_window_days: int


class VariantDetail(BaseModel):
    variant_id: str
    product_id: str
    sku: str
    price_minor: int
    currency: str
    attributes: dict
    available_stock: int
    status: str


class InventoryStatus(BaseModel):
    variant_id: str
    available: int
    quantity: int
    reserved: int


class PriceInfo(BaseModel):
    variant_id: str
    price_minor: int
    currency: str


class DeliveryEstimate(BaseModel):
    variant_id: str
    estimated_days: int
    carrier: str = "standard"


class ReturnPolicy(BaseModel):
    merchant_id: str
    return_allowed: bool
    return_window_days: int
    conditions: list[str]


class TotalResult(BaseModel):
    unit_price_minor: int
    quantity: int
    discount_minor: int
    total_amount_minor: int


class OrderProposalOutput(BaseModel):
    """Output of the propose_order tool — passed to Governance."""
    journey_id: str
    merchant_id: str
    authorization_id: str
    variant_id: str
    quantity: int
    unit_price_minor: int
    total_amount_minor: int
    currency: str
    buyer_type: str
    discount_minor: int
    idempotency_key: str


# ─────────────────────────────────────────────────────────────────
# Tool Implementations
# ─────────────────────────────────────────────────────────────────

class BuyerTools:
    """
    All 9 buyer agent tool implementations.
    Each tool validates its output with Pydantic before returning.
    The Buyer Agent MAY call these tools; it MUST NOT call forbidden tools.
    """

    def __init__(self, db: AsyncSession, merchant_id: str):
        self.db = db
        self.merchant_id = merchant_id

    async def search_products(
        self,
        query: Optional[str] = None,
        category: Optional[str] = None,
        min_price: Optional[int] = None,
        max_price: Optional[int] = None,
        attributes: Optional[dict] = None,
        in_stock_only: bool = True,
        limit: int = 20,
    ) -> list[ProductSearchResult]:
        """
        Tool 1: Search products in merchant catalog.
        Filters by category, price range, and structured attributes (JSONB containment).
        Never returns stale/cached inventory — always reads live DB.
        """
        check_tool_permission("search_products")

        stmt = (
            select(Variant, Product, Inventory)
            .join(Product, Variant.product_id == Product.id)
            .outerjoin(Inventory, Inventory.variant_id == Variant.id)
            .where(
                Product.merchant_id == self.merchant_id,
                Product.status == "active",
                Variant.status == "active",
            )
        )

        if category:
            stmt = stmt.where(Product.category == category)
        if min_price is not None:
            stmt = stmt.where(Variant.price_minor >= min_price)
        if max_price is not None:
            stmt = stmt.where(Variant.price_minor <= max_price)

        result = await self.db.execute(stmt.limit(limit))
        rows = result.all()

        # Fetch policy for return info
        policy_result = await self.db.execute(
            select(Policy)
            .where(Policy.merchant_id == self.merchant_id, Policy.is_active == True)
            .limit(1)
        )
        policy = policy_result.scalar_one_or_none()
        return_allowed = True
        return_window_days = 7
        if policy and policy.return_policy_json:
            return_allowed = policy.return_policy_json.get("return_allowed", True)
            return_window_days = policy.return_policy_json.get("return_window_days", 7)

        results = []
        for variant, product, inv in rows:
            available = (inv.quantity - inv.reserved) if inv else 0

            # Filter by attributes (structured containment)
            if attributes:
                variant_attrs = variant.attributes_json or {}
                if not all(variant_attrs.get(k) == v for k, v in attributes.items()):
                    continue

            if in_stock_only and available <= 0:
                continue

            # Text search filter — tokenize words excluding stop words
            if query:
                stop_words = {"buy", "find", "get", "search", "a", "an", "the", "for", "in", "with", "and", "of", "to"}
                tokens = [w for w in query.lower().split() if w not in stop_words and len(w) > 1]
                searchable = f"{product.name} {product.description or ''} {product.brand or ''} {product.category or ''}".lower()
                if tokens and not any(t in searchable for t in tokens):
                    continue

            # Validate output with Pydantic (INVARIANT I9)
            r = ProductSearchResult(
                variant_id=variant.id,
                product_id=product.id,
                product_name=product.name,
                sku=variant.sku,
                price_minor=variant.price_minor,
                currency=variant.currency,
                attributes=variant.attributes_json or {},
                brand=product.brand,
                category=product.category,
                available_stock=available,
                return_allowed=return_allowed,
                return_window_days=return_window_days,
            )
            results.append(r)

        return results

    async def get_variant(self, variant_id: str) -> VariantDetail:
        """Tool 3: Get full variant details including live inventory."""
        check_tool_permission("get_variant")

        variant = await self.db.get(Variant, variant_id)
        if not variant:
            raise ValueError(f"Variant {variant_id} not found")

        inv_result = await self.db.execute(
            select(Inventory).where(Inventory.variant_id == variant_id)
        )
        inv = inv_result.scalar_one_or_none()
        available = (inv.quantity - inv.reserved) if inv else 0

        return VariantDetail(
            variant_id=variant.id,
            product_id=variant.product_id,
            sku=variant.sku,
            price_minor=variant.price_minor,
            currency=variant.currency,
            attributes=variant.attributes_json or {},
            available_stock=available,
            status=variant.status,
        )

    async def check_inventory(self, variant_id: str) -> InventoryStatus:
        """
        Tool 4: Check live inventory for a variant.
        INVARIANT I4: Never returns cached values. Always reads from DB.
        """
        check_tool_permission("check_inventory")

        inv_result = await self.db.execute(
            select(Inventory).where(Inventory.variant_id == variant_id)
        )
        inv = inv_result.scalar_one_or_none()
        if inv is None:
            return InventoryStatus(variant_id=variant_id, available=0, quantity=0, reserved=0)

        return InventoryStatus(
            variant_id=variant_id,
            available=inv.quantity - inv.reserved,
            quantity=inv.quantity,
            reserved=inv.reserved,
        )

    async def get_price(self, variant_id: str) -> PriceInfo:
        """Tool 5: Get current live price for a variant from DB."""
        check_tool_permission("get_price")

        variant = await self.db.get(Variant, variant_id)
        if not variant:
            raise ValueError(f"Variant {variant_id} not found")

        return PriceInfo(
            variant_id=variant_id,
            price_minor=variant.price_minor,
            currency=variant.currency,
        )

    async def get_delivery(
        self, variant_id: str, address: Optional[dict] = None
    ) -> DeliveryEstimate:
        """Tool 6: Get estimated delivery time for a variant."""
        check_tool_permission("get_delivery")
        # Deterministic estimate for demo — real implementation would integrate shipping API
        return DeliveryEstimate(variant_id=variant_id, estimated_days=3, carrier="standard")

    async def get_return_policy(self, merchant_id: str) -> ReturnPolicy:
        """Tool 7: Get merchant return policy."""
        check_tool_permission("get_return_policy")

        policy_result = await self.db.execute(
            select(Policy)
            .where(Policy.merchant_id == merchant_id, Policy.is_active == True)
            .limit(1)
        )
        policy = policy_result.scalar_one_or_none()

        if policy and policy.return_policy_json:
            rp = policy.return_policy_json
            return ReturnPolicy(
                merchant_id=merchant_id,
                return_allowed=rp.get("return_allowed", True),
                return_window_days=rp.get("return_window_days", 7),
                conditions=rp.get("conditions", []),
            )
        return ReturnPolicy(merchant_id=merchant_id, return_allowed=True, return_window_days=7, conditions=[])

    def calculate_total(
        self, unit_price_minor: int, quantity: int, discount_minor: int = 0
    ) -> TotalResult:
        """
        Tool 8: Calculate order total in integer paise.
        INVARIANT: Uses integer arithmetic only. Never float.
        """
        check_tool_permission("calculate_total")
        from app.pricing.calculator import TotalCalculator
        total = TotalCalculator().calculate(unit_price_minor, quantity, discount_minor)
        return TotalResult(
            unit_price_minor=unit_price_minor,
            quantity=quantity,
            discount_minor=discount_minor,
            total_amount_minor=total,
        )

    async def propose_order(
        self,
        journey_id: str,
        authorization_id: str,
        variant_id: str,
        quantity: int,
        expected_amount_minor: int,
        currency: str,
        buyer_type: str = "individual",
        discount_minor: int = 0,
    ) -> OrderProposalOutput:
        """
        Tool 9: Propose a purchase order.
        INVARIANT: This tool DOES NOT execute payment. It produces a proposal only.
        The Governance Engine must approve before payment proceeds.
        """
        check_tool_permission("propose_order")

        # Generate deterministic idempotency key from journey + variant + amount
        idempotency_key = f"journey:{journey_id}:variant:{variant_id}:qty:{quantity}:amount:{expected_amount_minor}"

        return OrderProposalOutput(
            journey_id=journey_id,
            merchant_id=self.merchant_id,
            authorization_id=authorization_id,
            variant_id=variant_id,
            quantity=quantity,
            unit_price_minor=expected_amount_minor // quantity,
            total_amount_minor=expected_amount_minor,
            currency=currency,
            buyer_type=buyer_type,
            discount_minor=discount_minor,
            idempotency_key=idempotency_key,
        )
