"""
Razorpay Adapter — Thin wrapper around Razorpay SDK.
ALL calls MUST use Test Mode keys (rzp_test_...).
The adapter asserts test mode at construction time.

INVARIANT: This adapter NEVER handles live payments.
INVARIANT: The LLM has NO access to this class.
"""

import logging
from dataclasses import dataclass
from typing import Optional

import razorpay

from app.config import settings

logger = logging.getLogger(__name__)


@dataclass
class RazorpayOrderResult:
    id: str
    amount: int
    currency: str
    receipt: str
    status: str
    notes: dict


@dataclass
class RazorpayPaymentResult:
    id: str
    order_id: str
    amount: int
    currency: str
    status: str
    method: Optional[str]


class RazorpayAdapter:
    """
    Thin wrapper around the Razorpay SDK.
    Test mode is enforced: assertion on construction.
    All amounts are in minor units (paise for INR).
    """

    def __init__(
        self,
        key_id: str = settings.RAZORPAY_KEY_ID,
        key_secret: str = settings.RAZORPAY_KEY_SECRET,
    ):
        # GOLDEN INVARIANT: This must crash if called with non-test keys.
        assert key_id.startswith("rzp_test_"), (
            f"SECURITY VIOLATION: RazorpayAdapter MUST use test mode keys. "
            f"Got key_id starting with '{key_id[:15]}...'"
        )
        self._key_id = key_id
        self._client = razorpay.Client(auth=(key_id, key_secret))
        logger.info("RazorpayAdapter initialized with TEST MODE key: %s...", key_id[:20])

    def create_order(
        self,
        amount: int,
        currency: str,
        receipt: str,
        notes: Optional[dict] = None,
    ) -> RazorpayOrderResult:
        """
        Create a Razorpay order.
        amount: in minor units (paise for INR)
        receipt: max 40 characters per Razorpay API
        """
        if not isinstance(amount, int):
            raise TypeError(f"amount must be int paise, got {type(amount)}")
        if amount <= 0:
            raise ValueError(f"amount must be > 0, got {amount}")

        data = {
            "amount": amount,
            "currency": currency,
            "receipt": receipt[:40],  # Razorpay receipt max 40 chars
            "notes": notes or {},
        }
        logger.info("razorpay create_order amount=%d currency=%s receipt=%s", amount, currency, receipt[:40])
        response = self._client.order.create(data=data)
        return RazorpayOrderResult(
            id=response["id"],
            amount=response["amount"],
            currency=response["currency"],
            receipt=response.get("receipt", ""),
            status=response.get("status", "created"),
            notes=response.get("notes", {}),
        )

    def fetch_order(self, order_id: str) -> RazorpayOrderResult:
        response = self._client.order.fetch(order_id)
        return RazorpayOrderResult(
            id=response["id"],
            amount=response["amount"],
            currency=response["currency"],
            receipt=response.get("receipt", ""),
            status=response.get("status", ""),
            notes=response.get("notes", {}),
        )

    def fetch_payments_for_order(self, order_id: str) -> list[RazorpayPaymentResult]:
        response = self._client.order.payments(order_id)
        return [
            RazorpayPaymentResult(
                id=p["id"],
                order_id=p.get("order_id", order_id),
                amount=p["amount"],
                currency=p["currency"],
                status=p["status"],
                method=p.get("method"),
            )
            for p in response.get("items", [])
        ]

    def fetch_payment(self, payment_id: str) -> RazorpayPaymentResult:
        response = self._client.payment.fetch(payment_id)
        return RazorpayPaymentResult(
            id=response["id"],
            order_id=response.get("order_id", ""),
            amount=response["amount"],
            currency=response["currency"],
            status=response["status"],
            method=response.get("method"),
        )

    def verify_payment_signature(
        self, order_id: str, payment_id: str, signature: str
    ) -> bool:
        """
        Verify Razorpay payment signature via HMAC-SHA256.
        Returns True if valid, False if invalid.
        """
        try:
            self._client.utility.verify_payment_signature(
                {
                    "razorpay_order_id": order_id,
                    "razorpay_payment_id": payment_id,
                    "razorpay_signature": signature,
                }
            )
            return True
        except razorpay.errors.SignatureVerificationError:
            return False

    def verify_webhook_signature(self, body: bytes, signature: str, webhook_secret: str) -> bool:
        """
        Verify Razorpay webhook HMAC-SHA256 signature.
        SECURITY: Must be called before any business logic on webhook payloads.
        """
        import hashlib
        import hmac
        expected = hmac.new(
            webhook_secret.encode("utf-8"), body, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature)
