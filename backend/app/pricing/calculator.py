"""
Pricing Module — Integer Paise Arithmetic Only.
INVARIANT: All prices and totals are strictly 64-bit integer paise (minor units).
Float arithmetic is FORBIDDEN to prevent drift.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class TotalCalculation:
    unit_price_minor: int
    quantity: int
    discount_minor: int
    total_amount_minor: int


class TotalCalculator:
    """
    Calculates order totals using only integer arithmetic.
    INVARIANT: Returns int, never float.
    INVARIANT: Result is always >= 0 (never negative totals).
    """

    def calculate(
        self,
        unit_price_minor: int,
        quantity: int,
        discount_minor: int = 0,
    ) -> int:
        """
        Calculate total in paise (minor units).

        Args:
            unit_price_minor: Unit price in paise (must be positive integer).
            quantity: Number of units (must be positive integer).
            discount_minor: Discount amount in paise (non-negative integer).

        Returns:
            Total amount in paise as int (never float, never negative).

        Raises:
            TypeError: If any argument is not an integer.
            ValueError: If arguments violate invariants.
        """
        if not isinstance(unit_price_minor, int):
            raise TypeError(f"unit_price_minor must be int, got {type(unit_price_minor)}")
        if not isinstance(quantity, int):
            raise TypeError(f"quantity must be int, got {type(quantity)}")
        if not isinstance(discount_minor, int):
            raise TypeError(f"discount_minor must be int, got {type(discount_minor)}")
        if unit_price_minor <= 0:
            raise ValueError(f"unit_price_minor must be > 0, got {unit_price_minor}")
        if quantity <= 0:
            raise ValueError(f"quantity must be > 0, got {quantity}")
        if discount_minor < 0:
            raise ValueError(f"discount_minor must be >= 0, got {discount_minor}")

        subtotal: int = unit_price_minor * quantity
        total: int = max(0, subtotal - discount_minor)

        # Final assertion: result must be an integer
        assert isinstance(total, int), "CRITICAL: Total calculation produced non-integer"
        return total

    def calculate_full(
        self,
        unit_price_minor: int,
        quantity: int,
        discount_minor: int = 0,
    ) -> TotalCalculation:
        """Return full breakdown including intermediate values."""
        total = self.calculate(unit_price_minor, quantity, discount_minor)
        return TotalCalculation(
            unit_price_minor=unit_price_minor,
            quantity=quantity,
            discount_minor=discount_minor,
            total_amount_minor=total,
        )

    @staticmethod
    def paise_to_rupees_display(paise: int) -> str:
        """Convert paise to display string (₹X,XXX.XX). ONLY for display, never for calculation."""
        if not isinstance(paise, int):
            raise TypeError("paise must be int for display conversion")
        rupees = paise // 100
        paisa_remainder = paise % 100
        return f"₹{rupees:,}.{paisa_remainder:02d}"
