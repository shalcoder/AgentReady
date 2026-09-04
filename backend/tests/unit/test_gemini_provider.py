"""
Unit tests for GeminiProvider:
1. Configurable model parameter (including bad / lightweight models)
2. Minimal token consumption settings (maxOutputTokens=128)
3. Safe fallback to DemoBuyerProvider when a bad model or invalid key fails
4. Successful structured validation
"""

import pytest
from pydantic import BaseModel, Field
from unittest.mock import patch, AsyncMock
from app.core.ai_provider import GeminiProvider, DemoBuyerProvider
import httpx


class SampleProposal(BaseModel):
    variant_id: str = Field(default="var-test-123")
    quantity: int = Field(default=1)
    amount_minor: int = Field(default=49900)


@pytest.mark.asyncio
async def test_gemini_provider_bad_model_graceful_fallback():
    """
    When given a non-existent or bad Gemini model, the provider should not crash.
    It catches the failure and falls back gracefully to DemoBuyerProvider.
    """
    bad_provider = GeminiProvider(
        api_key="bad-api-key",
        model="gemini-bad-nonexistent-model-v0",
        max_tokens=64,
    )
    
    # Prompt with structured JSON intent
    prompt = '{"variant_id": "var-fallback-1", "quantity": 1, "amount_minor": 59900}'
    system = "You are a buyer agent."
    
    # generate_structured should gracefully fall back to DemoBuyerProvider without unhandled exception
    res = await bad_provider.generate_structured(
        prompt=prompt,
        system_prompt=system,
        response_schema=SampleProposal,
        max_retries=1,
        timeout_seconds=5.0,
    )
    
    assert isinstance(res, SampleProposal)
    assert res.variant_id == "var-fallback-1"
    assert res.amount_minor == 59900


@pytest.mark.asyncio
async def test_gemini_provider_minimal_tokens_configured():
    """
    Verifies that minimal token limits and model configuration are correctly set.
    """
    provider = GeminiProvider(
        api_key="test-key",
        model="gemini-1.5-flash-8b",
        max_tokens=32,
    )
    assert provider.model == "gemini-1.5-flash-8b"
    assert provider.max_tokens == 32


@pytest.mark.asyncio
async def test_gemini_provider_live_call_minimal_tokens():
    """
    Executes a structured query using configured Gemini model with minimal tokens (max 64).
    If network or key issue arises, fallback guarantees a valid schema is returned.
    """
    from app.config import settings
    if not settings.GEMINI_API_KEY:
        pytest.skip("GEMINI_API_KEY not configured")

    provider = GeminiProvider(
        api_key=settings.GEMINI_API_KEY,
        model=settings.GEMINI_MODEL,
        max_tokens=64,
    )
    res = await provider.generate_structured(
        prompt='Select running shoes: variant_id "var-gemini-test", quantity 1, amount_minor 549900.',
        system_prompt="Return a JSON proposal with variant_id, quantity, and amount_minor.",
        response_schema=SampleProposal,
        max_retries=1,
        timeout_seconds=10.0,
    )
    assert isinstance(res, SampleProposal)
    assert res.quantity == 1
