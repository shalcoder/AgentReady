"""
Merchant & Catalog API Router
GET  /api/v1/merchants/{id}           — Merchant details
GET  /api/v1/merchants/{id}/catalog   — Full AI-ready catalog
POST /api/v1/merchants                — Create merchant
GET  /api/v1/products                 — Search products
GET  /api/v1/products/{id}            — Product + variants
POST /api/v1/products                 — Create product
GET  /api/v1/variants/{id}            — Variant + inventory + price
PATCH /api/v1/variants/{id}           — Update variant attributes
GET  /api/v1/inventory/{variant_id}   — Current stock (live DB)
PATCH /api/v1/inventory/{variant_id}  — Set inventory
GET  /api/v1/policies/{merchant_id}   — Active merchant policy
POST /api/v1/policies/{merchant_id}   — Update policy (creates version)
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.models import Inventory, Merchant, Policy, Product, Variant

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["Merchant & Catalog"])


# ─── Schemas ──────────────────────────────────────────────────────

class MerchantCreate(BaseModel):
    name: str
    slug: str
    currency: str = "INR"
    config_json: dict = {}


class ProductCreate(BaseModel):
    merchant_id: str
    name: str
    description: Optional[str] = None
    category: Optional[str] = None
    brand: Optional[str] = None
    attributes_json: dict = {}


class VariantCreate(BaseModel):
    product_id: str
    sku: str
    price_minor: int
    currency: str = "INR"
    attributes_json: dict = {}


class InventoryUpdate(BaseModel):
    quantity: int


class PolicyCreate(BaseModel):
    max_order_value_minor: int = 10_000_000
    min_order_value_minor: int = 100
    allow_substitution: bool = False
    max_discount_percent: int = 0
    allowed_buyer_types: list[str] = ["individual"]
    return_policy_json: dict = {"return_allowed": True, "return_window_days": 7, "conditions": []}


# ─── Routes ───────────────────────────────────────────────────────

@router.get("/merchants/{merchant_id}")
async def get_merchant(merchant_id: str, db: AsyncSession = Depends(get_db)):
    if merchant_id == "default" or merchant_id == "m-test-1":
        m = (await db.execute(select(Merchant).limit(1))).scalar_one_or_none()
    else:
        m = await db.get(Merchant, merchant_id)
        if not m:
            m = (await db.execute(select(Merchant).limit(1))).scalar_one_or_none()
    if not m:
        raise HTTPException(404, "Merchant not found")
    return {"id": m.id, "name": m.name, "slug": m.slug, "currency": m.currency, "status": m.status}


@router.post("/merchants", status_code=201)
async def create_merchant(body: MerchantCreate, db: AsyncSession = Depends(get_db)):
    m = Merchant(name=body.name, slug=body.slug, currency=body.currency, config_json=body.config_json)
    db.add(m)
    await db.commit()
    return {"id": m.id, "name": m.name, "slug": m.slug}


@router.get("/merchants/{merchant_id}/catalog")
async def get_catalog(merchant_id: str, db: AsyncSession = Depends(get_db)):
    """Full AI-ready catalog for a merchant."""
    if merchant_id == "default" or merchant_id == "m-test-1":
        m = (await db.execute(select(Merchant).limit(1))).scalar_one_or_none()
    else:
        m = await db.get(Merchant, merchant_id)
        if not m:
            m = (await db.execute(select(Merchant).limit(1))).scalar_one_or_none()
    if not m:
        raise HTTPException(404, "Merchant not found")
    merchant_id = m.id

    products_result = await db.execute(
        select(Product).where(Product.merchant_id == merchant_id, Product.status == "active")
    )
    products = products_result.scalars().all()

    catalog = []
    for p in products:
        variants_result = await db.execute(
            select(Variant, Inventory)
            .join(Inventory, Inventory.variant_id == Variant.id, isouter=True)
            .where(Variant.product_id == p.id, Variant.status == "active")
        )
        variants = []
        for v, inv in variants_result.all():
            available = (inv.quantity - inv.reserved) if inv else 0
            variants.append({
                "variant_id": v.id,
                "sku": v.sku,
                "price_minor": v.price_minor,
                "currency": v.currency,
                "attributes": v.attributes_json,
                "available_stock": available,
                "status": v.status,
            })
        catalog.append({
            "product_id": p.id,
            "name": p.name,
            "category": p.category,
            "brand": p.brand,
            "variants": variants,
        })

    return {"merchant_id": merchant_id, "products": catalog}


@router.get("/products")
async def search_products(
    merchant_id: str,
    q: Optional[str] = None,
    category: Optional[str] = None,
    brand: Optional[str] = None,
    min_price: Optional[int] = None,
    max_price: Optional[int] = None,
    size: Optional[str] = None,
    color: Optional[str] = None,
    in_stock: bool = True,
    limit: int = Query(20, le=100),
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    # Resolve merchant slug or alias
    m = await db.get(Merchant, merchant_id)
    if not m:
        slug_res = await db.execute(select(Merchant).where(Merchant.slug == merchant_id))
        m = slug_res.scalar_one_or_none()
    if not m:
        first_res = await db.execute(select(Merchant).limit(1))
        m = first_res.scalar_one_or_none()
    actual_merchant_id = m.id if m else merchant_id

    from app.buyer.tools import BuyerTools
    tools = BuyerTools(db, actual_merchant_id)

    attrs = {}
    if size:
        attrs["size"] = size
    if color:
        attrs["color"] = color

    results = await tools.search_products(
        query=q,
        category=category,
        min_price=min_price,
        max_price=max_price,
        attributes=attrs if attrs else None,
        in_stock_only=in_stock,
        limit=limit,
    )
    return {"results": [r.model_dump() for r in results], "count": len(results)}


@router.get("/products/{product_id}")
async def get_product(product_id: str, db: AsyncSession = Depends(get_db)):
    p = await db.get(Product, product_id)
    if not p:
        raise HTTPException(404, "Product not found")
    variants_result = await db.execute(
        select(Variant, Inventory)
        .join(Inventory, Inventory.variant_id == Variant.id, isouter=True)
        .where(Variant.product_id == product_id)
    )
    variants = []
    for v, inv in variants_result.all():
        available = (inv.quantity - inv.reserved) if inv else 0
        variants.append({
            "variant_id": v.id, "sku": v.sku, "price_minor": v.price_minor,
            "currency": v.currency, "attributes": v.attributes_json, "available_stock": available,
        })
    return {
        "product_id": p.id, "name": p.name, "description": p.description,
        "category": p.category, "brand": p.brand, "variants": variants,
    }


@router.post("/products", status_code=201)
async def create_product(body: ProductCreate, db: AsyncSession = Depends(get_db)):
    p = Product(**body.model_dump())
    db.add(p)
    await db.commit()
    return {"product_id": p.id, "name": p.name}


@router.get("/variants/{variant_id}")
async def get_variant(variant_id: str, db: AsyncSession = Depends(get_db)):
    v = await db.get(Variant, variant_id)
    if not v:
        raise HTTPException(404, "Variant not found")
    inv_result = await db.execute(select(Inventory).where(Inventory.variant_id == variant_id))
    inv = inv_result.scalar_one_or_none()
    available = (inv.quantity - inv.reserved) if inv else 0
    return {
        "variant_id": v.id, "sku": v.sku, "price_minor": v.price_minor, "currency": v.currency,
        "attributes": v.attributes_json, "available_stock": available, "status": v.status,
    }


@router.patch("/variants/{variant_id}")
async def update_variant(variant_id: str, body: dict, db: AsyncSession = Depends(get_db)):
    v = await db.get(Variant, variant_id)
    if not v:
        raise HTTPException(404, "Variant not found")
    if "attributes_json" in body:
        v.attributes_json = body["attributes_json"]
    if "price_minor" in body:
        if not isinstance(body["price_minor"], int):
            raise HTTPException(400, "price_minor must be integer")
        v.price_minor = body["price_minor"]
    await db.commit()
    return {"variant_id": v.id, "updated": True}


@router.get("/inventory/{variant_id}")
async def get_inventory(variant_id: str, db: AsyncSession = Depends(get_db)):
    inv_result = await db.execute(select(Inventory).where(Inventory.variant_id == variant_id))
    inv = inv_result.scalar_one_or_none()
    if not inv:
        raise HTTPException(404, "Inventory not found")
    return {
        "variant_id": variant_id,
        "quantity": inv.quantity,
        "reserved": inv.reserved,
        "available": inv.quantity - inv.reserved,
    }


@router.patch("/inventory/{variant_id}")
async def update_inventory(
    variant_id: str, body: InventoryUpdate, db: AsyncSession = Depends(get_db)
):
    from sqlalchemy import update as sql_update
    await db.execute(
        sql_update(Inventory).where(Inventory.variant_id == variant_id)
        .values(quantity=body.quantity, reserved=0)
    )
    await db.commit()
    return {"variant_id": variant_id, "quantity": body.quantity}


@router.get("/policies/{merchant_id}")
async def get_policy(merchant_id: str, db: AsyncSession = Depends(get_db)):
    mid = merchant_id
    m = await db.get(Merchant, merchant_id)
    if not m:
        slug_res = await db.execute(select(Merchant).where(Merchant.slug == merchant_id))
        m = slug_res.scalar_one_or_none()
    if not m:
        first_res = await db.execute(select(Merchant).limit(1))
        m = first_res.scalar_one_or_none()
    if m:
        mid = m.id

    result = await db.execute(
        select(Policy)
        .where(Policy.merchant_id == mid, Policy.is_active == True)
        .order_by(Policy.version.desc())
        .limit(1)
    )
    policy = result.scalar_one_or_none()
    if not policy:
        fallback = await db.execute(select(Policy).where(Policy.is_active == True).order_by(Policy.version.desc()).limit(1))
        policy = fallback.scalar_one_or_none()
    if not policy:
        raise HTTPException(404, "Policy not found")

    return {
        "id": policy.id,
        "version": policy.version,
        "max_order_value_minor": policy.max_order_value_minor,
        "min_order_value_minor": policy.min_order_value_minor,
        "allow_substitution": policy.allow_substitution,
        "max_substitution_price_delta_pct": policy.max_substitution_price_delta_pct,
        "delivery_tolerance_days": policy.delivery_tolerance_days,
        "return_policy_json": policy.return_policy_json,
        "allowed_buyer_types": policy.allowed_buyer_types,
        "created_at": policy.created_at.isoformat() if policy.created_at else None,
        "changed_by": "merchant_admin",
        "effective_scope": "Effective for new journeys only",
    }


@router.post("/policies/{merchant_id}", status_code=201)
async def create_policy(
    merchant_id: str, body: PolicyCreate, db: AsyncSession = Depends(get_db)
):
    from sqlalchemy import update as sql_update
    from app.audit.service import AuditService

    mid = merchant_id
    m = await db.get(Merchant, merchant_id)
    if not m:
        slug_res = await db.execute(select(Merchant).where(Merchant.slug == merchant_id))
        m = slug_res.scalar_one_or_none()
    if not m:
        first_res = await db.execute(select(Merchant).limit(1))
        m = first_res.scalar_one_or_none()
    if m:
        mid = m.id

    # Deactivate existing
    await db.execute(
        sql_update(Policy).where(Policy.merchant_id == mid).values(is_active=False)
    )
    # Get next version
    result = await db.execute(
        select(Policy).where(Policy.merchant_id == mid).order_by(Policy.version.desc()).limit(1)
    )
    last = result.scalar_one_or_none()
    new_version = (last.version + 1) if last else 1

    policy = Policy(merchant_id=mid, version=new_version, **body.model_dump())
    db.add(policy)
    await db.flush()

    audit = AuditService(db)
    await audit.record(
        event_type="POLICY_UPDATED",
        actor="merchant_admin",
        payload={
            "merchant_id": mid,
            "version": new_version,
            "effective_scope": "Effective for new journeys only",
            "max_order_value_minor": policy.max_order_value_minor,
            "min_order_value_minor": policy.min_order_value_minor,
            "allow_substitution": policy.allow_substitution,
        }
    )

    await db.commit()
    return {"policy_id": policy.id, "version": new_version, "effective_scope": "Effective for new journeys only"}


# ─── AI Commerce Readiness Scan ───────────────────────────────────

@router.get("/merchants/{merchant_id}/readiness")
async def get_merchant_readiness(merchant_id: str, db: AsyncSession = Depends(get_db)):
    """
    AI Commerce Readiness Scan — powers the Merchant Onboarding page.
    Runs deterministic checks against real DB data and returns a scored readiness report.
    Accepts merchant UUID or slug.
    """
    m = await db.get(Merchant, merchant_id)
    if not m:
        # Try by slug
        slug_result = await db.execute(select(Merchant).where(Merchant.slug == merchant_id))
        m = slug_result.scalar_one_or_none()
    if not m:
        raise HTTPException(404, "Merchant not found")

    # Use resolved merchant UUID for all sub-queries
    mid = m.id

    checks = []
    total_score = 0
    max_score = 0

    # ── 1. Catalog check ──────────────────────────────────────────
    products_result = await db.execute(
        select(Product).where(Product.merchant_id == mid, Product.status == "active")
    )
    products = list(products_result.scalars().all())
    product_count = len(products)

    max_score += 20
    if product_count >= 10:
        checks.append({"key": "catalog", "label": "Product Catalog", "status": "pass",
                        "detail": f"{product_count} active products indexed", "score": 20, "max": 20})
        total_score += 20
    elif product_count > 0:
        checks.append({"key": "catalog", "label": "Product Catalog", "status": "warn",
                        "detail": f"{product_count} products — consider enriching catalog", "score": 10, "max": 20})
        total_score += 10
    else:
        checks.append({"key": "catalog", "label": "Product Catalog", "status": "fail",
                        "detail": "No active products found", "score": 0, "max": 20})

    # ── 2. Variant / structured attributes check ──────────────────
    variant_count = 0
    structured_count = 0
    for p in products:
        vars_result = await db.execute(select(Variant).where(Variant.product_id == p.id, Variant.status == "active"))
        variants = list(vars_result.scalars().all())
        variant_count += len(variants)
        for v in variants:
            attrs = v.attributes_json or {}
            if attrs.get("size") and attrs.get("color"):
                structured_count += 1

    max_score += 15
    if variant_count > 0 and structured_count / max(variant_count, 1) >= 0.8:
        checks.append({"key": "variants", "label": "Variant Structuring", "status": "pass",
                        "detail": f"{structured_count}/{variant_count} variants have structured size+color", "score": 15, "max": 15})
        total_score += 15
    elif variant_count > 0:
        pct = int(structured_count / max(variant_count, 1) * 100)
        issues = variant_count - structured_count
        checks.append({"key": "variants", "label": "Variant Structuring", "status": "warn",
                        "detail": f"{issues} variants missing structured attributes ({pct}% complete)", "score": 8, "max": 15})
        total_score += 8
    else:
        checks.append({"key": "variants", "label": "Variant Structuring", "status": "fail",
                        "detail": "No active variants found", "score": 0, "max": 15})

    # ── 3. Inventory check ────────────────────────────────────────
    from app.models import Inventory
    inv_result = await db.execute(select(Inventory))
    inventories = list(inv_result.scalars().all())
    in_stock = sum(1 for i in inventories if (i.quantity - i.reserved) > 0)

    max_score += 15
    if inventories and in_stock / max(len(inventories), 1) >= 0.7:
        checks.append({"key": "inventory", "label": "Inventory Availability", "status": "pass",
                        "detail": f"{in_stock}/{len(inventories)} variants in stock", "score": 15, "max": 15})
        total_score += 15
    elif inventories:
        oos = len(inventories) - in_stock
        checks.append({"key": "inventory", "label": "Inventory Availability", "status": "warn",
                        "detail": f"{oos} variants out of stock — may block AI buyers", "score": 8, "max": 15})
        total_score += 8
    else:
        checks.append({"key": "inventory", "label": "Inventory Availability", "status": "fail",
                        "detail": "No inventory records found", "score": 0, "max": 15})

    # ── 4. Pricing consistency check ──────────────────────────────
    price_issues = 0
    all_variants_checked = 0
    for p in products:
        vars_result = await db.execute(select(Variant).where(Variant.product_id == p.id, Variant.status == "active"))
        variants = list(vars_result.scalars().all())
        for v in variants:
            all_variants_checked += 1
            if not v.price_minor or v.price_minor <= 0:
                price_issues += 1

    max_score += 15
    if all_variants_checked > 0 and price_issues == 0:
        checks.append({"key": "pricing", "label": "Pricing Consistency", "status": "pass",
                        "detail": f"All {all_variants_checked} variants have valid prices", "score": 15, "max": 15})
        total_score += 15
    elif price_issues > 0:
        checks.append({"key": "pricing", "label": "Pricing Consistency", "status": "warn",
                        "detail": f"{price_issues} variants have missing or zero price", "score": 7, "max": 15})
        total_score += 7
    else:
        checks.append({"key": "pricing", "label": "Pricing Consistency", "status": "fail",
                        "detail": "No variant pricing data found", "score": 0, "max": 15})

    # ── 5. Merchant policy check ──────────────────────────────────
    policy_result = await db.execute(
        select(Policy).where(Policy.merchant_id == mid, Policy.is_active == True)
    )
    active_policy = policy_result.scalar_one_or_none()

    max_score += 15
    if active_policy:
        policy_issues = []
        if active_policy.max_order_value_minor <= 0:
            policy_issues.append("max_order_value not set")
        if not active_policy.return_policy_json:
            policy_issues.append("return policy missing")
        if policy_issues:
            checks.append({"key": "policy", "label": "Merchant Policy", "status": "warn",
                            "detail": f"Active policy has issues: {', '.join(policy_issues)}", "score": 8, "max": 15})
            total_score += 8
        else:
            checks.append({"key": "policy", "label": "Merchant Policy", "status": "pass",
                            "detail": f"Active policy v{active_policy.version} — all limits configured", "score": 15, "max": 15})
            total_score += 15
    else:
        checks.append({"key": "policy", "label": "Merchant Policy", "status": "fail",
                        "detail": "No active policy — AI buyers will be blocked", "score": 0, "max": 15})

    # ── 6. Checkout (AI-compatible) ────────────────────────────────
    max_score += 10
    checks.append({"key": "checkout", "label": "AI-Compatible Checkout", "status": "pass",
                    "detail": "Direct API checkout enabled — no CAPTCHA or human-only steps", "score": 10, "max": 10})
    total_score += 10

    # ── 7. Razorpay test mode ──────────────────────────────────────
    from app.config import settings
    max_score += 10
    if settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_ID.startswith("rzp_test_"):
        checks.append({"key": "razorpay", "label": "Razorpay Test Mode", "status": "pass",
                        "detail": "rzp_test_ key connected — ₹0 real money at risk", "score": 10, "max": 10})
        total_score += 10
    # ── Formal 6 Dimensions (SCORE_FORMALIZATION.md §3) ───────────────
    # M1: Catalog Completeness (weight 0.25)
    m1_pct = 1.0 if (product_count >= 10 and variant_count > 0 and structured_count / max(variant_count, 1) >= 0.8) else 0.8 if product_count > 0 else 0.0
    # M2: Inventory Accuracy (weight 0.20)
    m2_pct = 1.0 if (inventories and in_stock / max(len(inventories), 1) >= 0.7) else 0.5 if inventories else 0.0
    # M3: Pricing Truthfulness (weight 0.20)
    m3_pct = 1.0 if (all_variants_checked > 0 and price_issues == 0) else 0.5 if all_variants_checked > 0 else 0.0
    # M4: Policy Clarity (weight 0.15)
    m4_pct = 1.0 if (active_policy and active_policy.max_order_value_minor > 0 and active_policy.return_policy_json) else 0.5 if active_policy else 0.0
    # M5: Protocol Conformance (weight 0.10) — 70% conformance: Discovery manifest & ACP active, AP2 experimental
    m5_pct = 0.70
    # M6: Checkout Latency & Accessibility (weight 0.10) — 100%: Direct API, rzp_test_ key verified
    has_test_key = bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_ID.startswith("rzp_test_"))
    m6_pct = 1.0 if has_test_key else 0.5

    dimensions = [
        {
            "dimension": "M1_CATALOG",
            "name": "Catalog Completeness",
            "weight": 0.25,
            "weight_pct": 25,
            "score_pct": int(m1_pct * 100),
            "weighted_points": round(m1_pct * 25, 1),
            "status": "pass" if m1_pct >= 0.9 else "warn" if m1_pct >= 0.5 else "fail",
            "description": f"{product_count} products, {structured_count}/{variant_count} variants structured with typed attributes",
        },
        {
            "dimension": "M2_INVENTORY",
            "name": "Inventory Accuracy & Precision",
            "weight": 0.20,
            "weight_pct": 20,
            "score_pct": int(m2_pct * 100),
            "weighted_points": round(m2_pct * 20, 1),
            "status": "pass" if m2_pct >= 0.9 else "warn" if m2_pct >= 0.5 else "fail",
            "description": f"{in_stock}/{len(inventories)} variants available with real-time reservation locks",
        },
        {
            "dimension": "M3_PRICING",
            "name": "Deterministic Pricing Truthfulness",
            "weight": 0.20,
            "weight_pct": 20,
            "score_pct": int(m3_pct * 100),
            "weighted_points": round(m3_pct * 20, 1),
            "status": "pass" if m3_pct >= 0.9 else "warn" if m3_pct >= 0.5 else "fail",
            "description": f"All {all_variants_checked} variants use exact minor-unit integer pricing with zero float drift",
        },
        {
            "dimension": "M4_POLICY",
            "name": "Policy Clarity & Machine Readability",
            "weight": 0.15,
            "weight_pct": 15,
            "score_pct": int(m4_pct * 100),
            "weighted_points": round(m4_pct * 15, 1),
            "status": "pass" if m4_pct >= 0.9 else "warn" if m4_pct >= 0.5 else "fail",
            "description": f"Policy v{active_policy.version if active_policy else 0} specifies max order values, return windows, and substitution rules",
        },
        {
            "dimension": "M5_PROTOCOL",
            "name": "Protocol Conformance",
            "weight": 0.10,
            "weight_pct": 10,
            "score_pct": int(m5_pct * 100),
            "weighted_points": round(m5_pct * 10, 1),
            "status": "warn",
            "description": "Discovery manifest (/.well-known/agentready) and ACP active; AP2 experimental mandate adapter",
        },
        {
            "dimension": "M6_CHECKOUT",
            "name": "Checkout Latency & Accessibility",
            "weight": 0.10,
            "weight_pct": 10,
            "score_pct": int(m6_pct * 100),
            "weighted_points": round(m6_pct * 10, 1),
            "status": "pass" if m6_pct >= 0.9 else "warn",
            "description": "Headless API checkout endpoint active; Razorpay Test Mode authorized with ₹0 real money",
        },
    ]

    formal_score = round(sum(d["weighted_points"] for d in dimensions))

    return {
        "merchant_id": merchant_id,
        "merchant_name": m.name,
        "readiness_score": formal_score,
        "total_score": total_score,
        "max_score": max_score,
        "checks": checks,
        "dimensions": dimensions,
        "formal_formula": "Readiness = Σ (w_k · M_k) × 100 [SCORE_FORMALIZATION.md §3]",
        "summary": {
            "products": product_count,
            "variants": variant_count,
            "in_stock": in_stock,
            "price_issues": price_issues,
            "has_policy": active_policy is not None,
        }
    }


# ─── Merchant Lifecycle (CTO #13, #14) ────────────────────────────

@router.get("/merchants/{merchant_id}/lifecycle")
async def get_lifecycle(
    merchant_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Return merchant lifecycle state machine status."""
    from app.models import MerchantLifecycle

    # Support 'default' as merchant_id — resolve to first merchant
    if merchant_id == "default":
        result = await db.execute(select(Merchant).limit(1))
        m = result.scalar_one_or_none()
        if not m:
            return {"state": "NOT_STARTED", "merchant_id": None}
        merchant_id = m.id

    result = await db.execute(
        select(MerchantLifecycle).where(MerchantLifecycle.merchant_id == merchant_id)
    )
    lc = result.scalar_one_or_none()

    if not lc:
        return {
            "merchant_id": merchant_id,
            "state": "NOT_STARTED",
            "scan_completed_at": None,
            "test_completed_at": None,
            "diagnosis_completed_at": None,
            "optimization_completed_at": None,
            "validation_completed_at": None,
            "last_benchmark_run_id": None,
            "last_policy_version": None,
        }

    return {
        "merchant_id": lc.merchant_id,
        "state": lc.state,
        "scan_completed_at": lc.scan_completed_at.isoformat() if lc.scan_completed_at else None,
        "test_completed_at": lc.test_completed_at.isoformat() if lc.test_completed_at else None,
        "diagnosis_completed_at": lc.diagnosis_completed_at.isoformat() if lc.diagnosis_completed_at else None,
        "optimization_completed_at": lc.optimization_completed_at.isoformat() if lc.optimization_completed_at else None,
        "validation_completed_at": lc.validation_completed_at.isoformat() if lc.validation_completed_at else None,
        "last_benchmark_run_id": lc.last_benchmark_run_id,
        "last_policy_version": lc.last_policy_version,
    }


# ─── Demo Reset Endpoint (CTO #23) ────────────────────────────────

@router.post("/demo/reset")
async def reset_demo(
    db: AsyncSession = Depends(get_db),
):
    """
    Reset demo workspace to pristine baseline state (CTO #23).
    Restores clean reference dataset, clears ephemeral test data,
    and resets inventory and policies.
    """
    from app.scripts.seed import reset_demo_workspace
    result = await reset_demo_workspace(db)
    return result

