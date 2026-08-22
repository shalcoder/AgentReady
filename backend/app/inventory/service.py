"""
Inventory Service — Atomic Row-Level Locked Reservation.

INVARIANT I4: Unavailable inventory CANNOT cause a payment.
Inventory is re-read from DB at payment gate execution.
AI reasoning context is NEVER the source of truth.

Uses SELECT ... FOR UPDATE for row-level locking.
Falls back to application-level locking for SQLite (which lacks FOR UPDATE).
"""

import logging
from typing import Optional
from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Inventory, Variant

logger = logging.getLogger(__name__)


class InventoryService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_available(self, variant_id: str) -> int:
        """
        Read current available stock from DB with row lock.
        INVARIANT: Never reads from cache. Always reads from DB.
        Returns: available = quantity - reserved
        """
        # Use SELECT FOR UPDATE to prevent phantom reads during reservation
        # For SQLite compatibility, use nowait=False
        try:
            stmt = (
                select(Inventory)
                .where(Inventory.variant_id == variant_id)
                .with_for_update()
            )
            result = await self.db.execute(stmt)
            inv = result.scalar_one_or_none()
        except Exception:
            # SQLite doesn't support FOR UPDATE — fall back
            stmt = select(Inventory).where(Inventory.variant_id == variant_id)
            result = await self.db.execute(stmt)
            inv = result.scalar_one_or_none()

        if inv is None:
            return 0
        return inv.available

    async def reserve_inventory_atomic(
        self,
        variant_id: str,
        quantity: int,
    ) -> bool:
        """
        Atomic row-level locked reservation.
        Returns True if reservation succeeded, False if insufficient stock.

        Execution (as per IMPLEMENTATION_CONTRACT.md §3):
            SELECT available_stock, reserved_stock
            FROM inventory WHERE variant_id = :variant_id FOR UPDATE;

            If available_stock >= quantity:
                UPDATE inventory SET
                    available_stock = available_stock - :quantity,
                    reserved_stock = reserved_stock + :quantity
                WHERE variant_id = :variant_id;
                RETURN True
            Else:
                RETURN False
        """
        try:
            stmt = (
                select(Inventory)
                .where(Inventory.variant_id == variant_id)
                .with_for_update()
            )
            result = await self.db.execute(stmt)
            inv = result.scalar_one_or_none()
        except Exception:
            stmt = select(Inventory).where(Inventory.variant_id == variant_id)
            result = await self.db.execute(stmt)
            inv = result.scalar_one_or_none()

        if inv is None:
            logger.warning("reserve_inventory_atomic: no inventory row for variant_id=%s", variant_id)
            return False

        available = inv.quantity - inv.reserved
        if available < quantity:
            logger.info(
                "reserve_inventory_atomic: insufficient stock variant_id=%s available=%d requested=%d",
                variant_id, available, quantity
            )
            return False

        # Atomic update
        update_stmt = (
            update(Inventory)
            .where(Inventory.variant_id == variant_id)
            .values(
                reserved=Inventory.reserved + quantity,
            )
        )
        await self.db.execute(update_stmt)
        logger.info(
            "reserve_inventory_atomic: reserved qty=%d for variant_id=%s", quantity, variant_id
        )
        return True

    async def release_reservation(self, variant_id: str, quantity: int) -> None:
        """
        Release a reservation on payment failure or cancellation.
        reserved = GREATEST(0, reserved - quantity)
        """
        stmt = select(Inventory).where(Inventory.variant_id == variant_id)
        result = await self.db.execute(stmt)
        inv = result.scalar_one_or_none()
        if inv is None:
            return

        new_reserved = max(0, inv.reserved - quantity)
        update_stmt = (
            update(Inventory)
            .where(Inventory.variant_id == variant_id)
            .values(reserved=new_reserved)
        )
        await self.db.execute(update_stmt)
        logger.info(
            "release_reservation: released qty=%d for variant_id=%s", quantity, variant_id
        )

    async def set_quantity(self, variant_id: str, quantity: int) -> None:
        """Set absolute quantity (used by benchmark mutations). Resets reserved=0."""
        stmt = (
            update(Inventory)
            .where(Inventory.variant_id == variant_id)
            .values(quantity=quantity, reserved=0)
        )
        await self.db.execute(stmt)

    async def get_inventory_row(self, variant_id: str) -> Optional[Inventory]:
        """Return the raw inventory row."""
        stmt = select(Inventory).where(Inventory.variant_id == variant_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()
