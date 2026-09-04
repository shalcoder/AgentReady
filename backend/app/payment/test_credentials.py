"""
Test Credential Provider — AP2-Aligned Synthetic Test Credentials.
SECURITY: Exposes metadata only. NEVER handles bank passwords, UPI PINs, or OTPs.
Test credentials map to official Razorpay Test Mode documented identifiers.
"""

from typing import Optional
from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(prefix="/api/v1/test", tags=["Test Credentials"])


class TestCredentialMetadata(BaseModel):
    environment: str = "RAZORPAY_TEST"
    method: str = "UPI"
    credential_ref: str = "rzp_test_success_upi"
    display_value: str = "success@razorpay"
    real_money: bool = False
    requires_user_secret: bool = False
    description: str = "Official Razorpay documented Test Mode UPI VPA for automated transaction verification"
    scope: dict = {
        "merchant_id": "runfast-sports",
        "currency": "INR",
    }
    supported_methods: list[dict] = [
        {
            "method": "upi",
            "identifier": "success@razorpay",
            "name": "Razorpay Test UPI (Auto-Success)",
            "instructions": "In Razorpay Checkout, select UPI and enter success@razorpay",
        },
        {
            "method": "card",
            "identifier": "4111 1111 1111 1111",
            "name": "Razorpay Test Card (Auto-Success)",
            "instructions": "In Razorpay Checkout, enter 4111 1111 1111 1111, any valid future expiry and 123 CVV",
        },
    ]


@router.get("/payment-credentials", response_model=TestCredentialMetadata)
async def get_test_payment_credentials():
    """
    Retrieve synthetic test payment credential metadata.
    Does NOT release or execute banking credentials.
    Adheres to AP2 credential provider separation principles.
    """
    return TestCredentialMetadata()
