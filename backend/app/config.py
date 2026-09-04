"""
AgentReady Configuration
All settings loaded from environment variables.
GOLDEN INVARIANT: Backend crashes immediately if RAZORPAY_KEY_ID does not start with rzp_test_
"""

from pydantic_settings import BaseSettings
from typing import Literal
import sys


class Settings(BaseSettings):
    # Application
    APP_ENV: Literal["development", "production-demo"] = "development"
    APP_NAME: str = "agentready"
    SECRET_KEY: str = "CHANGE_THIS_IN_PRODUCTION"

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./agentready.db"

    # Razorpay (ALWAYS test keys — enforced below)
    RAZORPAY_KEY_ID: str = "rzp_test_placeholder"
    RAZORPAY_KEY_SECRET: str = "placeholder_secret"
    RAZORPAY_WEBHOOK_SECRET: str = "placeholder_webhook_secret"
    RAZORPAY_MODE: Literal["test"] = "test"

    # AI Provider
    AI_PROVIDER: Literal["ollama", "gemini", "demo"] = "demo"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:14b"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_MAX_TOKENS: int = 128

    # Circuit Breaker Limits — LLM cannot override these
    MAX_AGENT_STEPS: int = 12
    MAX_TOOL_CALLS: int = 20
    MAX_REPLANS: int = 3
    MAX_STEP_TIMEOUT: float = 15.0
    MAX_LLM_CALLS_PER_JOURNEY: int = 15
    MAX_BENCHMARK_CASES: int = 100
    MAX_AGENT_RETRIES: int = 2
    MAX_ORDER_CREATION_ATTEMPTS: int = 1
    MAX_PAYMENT_EXECUTION_ATTEMPTS: int = 1

    # Rate Limiting
    RATE_LIMIT_GLOBAL: str = "60/minute"
    RATE_LIMIT_SENSITIVE: str = "10/minute"

    # CORS allowed origins
    ALLOWED_ORIGINS: list[str] = ["http://localhost:3000", "https://app.agentready.ai"]

    # Frontend
    NEXT_PUBLIC_API_URL: str = "http://localhost:8000"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "case_sensitive": True}


def _validate_and_get_settings() -> Settings:
    s = Settings()
    # GOLDEN INVARIANT: Zero-Real-Money Assertion
    # Backend CRASHES IMMEDIATELY on startup if RAZORPAY_KEY_ID does not start with rzp_test_
    if not s.RAZORPAY_KEY_ID.startswith("rzp_test_"):
        print(
            f"FATAL: RAZORPAY_KEY_ID must start with 'rzp_test_' (got: {s.RAZORPAY_KEY_ID[:20]}...).\n"
            "This process will not start with live Razorpay credentials. "
            "No real money may move through AgentReady.",
            file=sys.stderr
        )
        sys.exit(1)
    return s


settings = _validate_and_get_settings()
