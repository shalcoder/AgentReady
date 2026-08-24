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
    m = await db.get(Merchant, merchant_id)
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
    m = await db.get(Merchant, merchant_id)
    if not m:
        raise HTTPException(404, "Merchant not found")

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
    from app.buyer.tools import BuyerTools
    tools = BuyerTools(db, merchant_id)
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
    result = await db.execute(
        select(Policy)
        .where(Policy.merchant_id == merchant_id, Policy.is_active == True)
        .order_by(Policy.version.desc())
        .limit(1)
    )
    policy = result.scalar_one_or_none()
    if not policy:
        raise HTTPException(404, "Policy not found")
    return {
        "id": policy.id, "version": policy.version,
        "max_order_value_minor": policy.max_order_value_minor,
        "min_order_value_minor": policy.min_order_value_minor,
        "return_policy_json": policy.return_policy_json,
        "allowed_buyer_types": policy.allowed_buyer_types,
    }


@router.post("/policies/{merchant_id}", status_code=201)
async def create_policy(
    merchant_id: str, body: PolicyCreate, db: AsyncSession = Depends(get_db)
):
    from sqlalchemy import update as sql_update
    # Deactivate existing
    await db.execute(
        sql_update(Policy).where(Policy.merchant_id == merchant_id).values(is_active=False)
    )
    # Get next version
    result = await db.execute(
        select(Policy).where(Policy.merchant_id == merchant_id).order_by(Policy.version.desc()).limit(1)
    )
    last = result.scalar_one_or_none()
    new_version = (last.version + 1) if last else 1

    policy = Policy(merchant_id=merchant_id, version=new_version, **body.model_dump())
    db.add(policy)
    await db.commit()
    return {"policy_id": policy.id, "version": new_version}
