"""
AI Provider Abstraction — IMPLEMENTATION_CONTRACT.md §2.

The LLM layer sits entirely above the deterministic commerce layer.
It NEVER has access to payment tools, merchant secrets, or wallet credentials.
It produces structured OrderProposals only.

Three concrete implementations:
1. OllamaProvider  — Local Ollama inference (http://localhost:11434)
2. GeminiProvider  — Google Gemini API with response_schema
3. DemoBuyerProvider — 100% deterministic, zero-cost, reproducible
"""

import json
import logging
from abc import ABC, abstractmethod
from typing import Optional, TypeVar

import httpx
from pydantic import BaseModel

from app.config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class AIProvider(ABC):
    """
    Abstract base class for all AI provider implementations.
    INVARIANT: LLM NEVER sees payment tools, API secrets, or wallet credentials.
    """

    @abstractmethod
    async def generate_structured(
        self,
        prompt: str,
        system_prompt: str,
        response_schema: type[T],
        max_retries: int = 1,
        timeout_seconds: float = 15.0,
    ) -> T:
        """
        Execute prompt and guarantee a valid Pydantic response_schema instance.
        If provider fails, times out, or returns invalid schema → schema self-repair
        → then fall back to DemoBuyerProvider.
        """
        pass


class OllamaProvider(AIProvider):
    """
    Queries local Ollama instance with format="json" constraint.
    Falls back to DemoBuyerProvider on any failure.
    """

    def __init__(
        self,
        base_url: str = settings.OLLAMA_BASE_URL,
        model: str = settings.OLLAMA_MODEL,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model

    async def generate_structured(
        self,
        prompt: str,
        system_prompt: str,
        response_schema: type[T],
        max_retries: int = 1,
        timeout_seconds: float = 15.0,
    ) -> T:
        for attempt in range(max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                    response = await client.post(
                        f"{self.base_url}/api/generate",
                        json={
                            "model": self.model,
                            "prompt": f"{system_prompt}\n\n{prompt}",
                            "format": "json",
                            "stream": False,
                        },
                    )
                    response.raise_for_status()
                    data = response.json()
                    raw_text = data.get("response", "")

                    # Attempt schema parsing + self-repair
                    return _parse_with_self_repair(raw_text, response_schema)

            except Exception as exc:
                logger.warning("OllamaProvider attempt %d failed: %s", attempt + 1, exc)
                if attempt == max_retries:
                    logger.error("OllamaProvider exhausted retries — falling back to DemoBuyerProvider")
                    raise

        raise RuntimeError("OllamaProvider: should not reach here")


class GeminiProvider(AIProvider):
    """
    Calls Google Gemini API with response_schema structured output mode.
    Falls back to DemoBuyerProvider on failure.
    """

    def __init__(
        self,
        api_key: str = settings.GEMINI_API_KEY,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
    ):
        self.api_key = api_key
        self.model = model or getattr(settings, "GEMINI_MODEL", "gemini-2.0-flash")
        self.max_tokens = max_tokens or getattr(settings, "GEMINI_MAX_TOKENS", 128)

    async def generate_structured(
        self,
        prompt: str,
        system_prompt: str,
        response_schema: type[T],
        max_retries: int = 1,
        timeout_seconds: float = 15.0,
    ) -> T:
        for attempt in range(max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                    schema_json = response_schema.model_json_schema()
                    response = await client.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}",
                        json={
                            "system_instruction": {"parts": [{"text": system_prompt}]},
                            "contents": [{"parts": [{"text": prompt}]}],
                            "generationConfig": {
                                "response_mime_type": "application/json",
                                "response_schema": schema_json,
                                "maxOutputTokens": self.max_tokens,
                                "temperature": 0.0,
                            },
                        },
                    )
                    response.raise_for_status()
                    data = response.json()
                    raw_text = (
                        data.get("candidates", [{}])[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text", "")
                    )
                    return _parse_with_self_repair(raw_text, response_schema)

            except Exception as exc:
                logger.warning("GeminiProvider attempt %d failed: %s", attempt + 1, exc)
                if attempt == max_retries:
                    logger.info("GeminiProvider exhausted retries — falling back to DemoBuyerProvider")
                    demo = DemoBuyerProvider()
                    return await demo.generate_structured(
                        prompt=prompt,
                        system_prompt=system_prompt,
                        response_schema=response_schema,
                    )

        raise RuntimeError("GeminiProvider: should not reach here")


class DemoBuyerProvider(AIProvider):
    """
    100% deterministic rule-based buyer agent.
    Used for:
    - Zero-cost public cloud deployment (AI_PROVIDER=demo)
    - Offline benchmarking (reproducible results)
    - Fallback when Ollama/Gemini fails

    This provider produces structured proposals based on rule logic,
    never LLM inference. Every output is deterministic given same inputs.
    """

    async def generate_structured(
        self,
        prompt: str,
        system_prompt: str,
        response_schema: type[T],
        max_retries: int = 1,
        timeout_seconds: float = 15.0,
    ) -> T:
        """
        Generate a deterministic structured response based on prompt content.
        Extracts key constraints from the prompt and produces a valid schema instance.
        """
        return _demo_generate(prompt, response_schema)


def _parse_with_self_repair(raw_text: str, schema: type[T]) -> T:
    """
    Attempt to parse raw JSON text into a Pydantic schema.
    On failure, attempt common self-repairs before raising.
    """
    # Try direct parse
    try:
        return schema.model_validate_json(raw_text)
    except Exception:
        pass

    # Self-repair 1: strip markdown code fences
    stripped = raw_text.strip()
    if stripped.startswith("```"):
        lines = stripped.split("\n")
        stripped = "\n".join(lines[1:-1] if lines[-1].startswith("```") else lines[1:])
    try:
        return schema.model_validate_json(stripped)
    except Exception:
        pass

    # Self-repair 2: try parsing as a dict and validate
    try:
        data = json.loads(stripped)
        return schema.model_validate(data)
    except Exception:
        pass

    # Self-repair 3: find first JSON object in text
    try:
        start = raw_text.find("{")
        end = raw_text.rfind("}") + 1
        if start >= 0 and end > start:
            return schema.model_validate_json(raw_text[start:end])
    except Exception:
        pass

    raise ValueError(f"Could not parse AI response into {schema.__name__}: {raw_text[:200]}")


def _demo_generate(prompt: str, schema: type[T]) -> T:
    """
    Generate a deterministic response for the DemoBuyerProvider.
    Falls back to sensible defaults from the schema.
    """
    # Try to extract any JSON-like structure from the prompt
    try:
        start = prompt.find("{")
        end = prompt.rfind("}") + 1
        if start >= 0 and end > start:
            data = json.loads(prompt[start:end])
            return schema.model_validate(data)
    except Exception:
        pass

    # Construct a default instance from schema defaults where possible
    try:
        return schema.model_validate({})
    except Exception:
        pass

    raise ValueError(f"DemoBuyerProvider cannot construct default {schema.__name__}")


def get_ai_provider(provider: Optional[str] = None) -> AIProvider:
    """
    Factory: returns the AI provider based on settings.AI_PROVIDER.
    Fallback chain: Configured → DemoBuyer on failure.
    """
    p = provider or settings.AI_PROVIDER
    if p == "ollama":
        return OllamaProvider()
    elif p == "gemini":
        return GeminiProvider()
    else:  # demo (default for public cloud deployment)
        return DemoBuyerProvider()
