"""
AgentReady — FastAPI Application Entry Point.

Startup sequence:
  1. Validate startup invariants (rzp_test_ key, etc.)
  2. Initialize DB and create tables
  3. Seed demo merchant data
  4. Mount all routers
  5. Register middleware (CORS, rate limiting, structured logging)
  6. Register exception handlers
"""

import logging
import time
import uuid
from contextlib import asynccontextmanager
from typing import Callable

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import settings
from app.database import create_all_tables
from app.audit.service import AuditService

logger = structlog.get_logger(__name__)


def configure_structlog() -> None:
    """Configure structlog for structured JSON logging."""
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


configure_structlog()

# Rate Limiter
limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""
    logger.info("agentready_startup", version="1.1.0", env=settings.APP_ENV)

    # Create all DB tables (dev/test only — production uses Alembic)
    await create_all_tables()
    logger.info("db_tables_created")

    # Seed demo data
    from app.scripts.seed import run_seed
    await run_seed()

    logger.info("agentready_ready")
    yield

    # Shutdown
    logger.info("agentready_shutdown")


# FastAPI application
app = FastAPI(
    title="AgentReady",
    description="AI-Commerce Intelligence Platform — Test Mode Only",
    version="1.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Attach rate limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ─── CORS ─────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# ─── Request Logging Middleware ───────────────────────────────────

@app.middleware("http")
async def request_logging_middleware(request: Request, call_next: Callable) -> Response:
    """Inject correlation ID and log every request with timing."""
    correlation_id = request.headers.get("X-Correlation-ID", str(uuid.uuid4()))
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(correlation_id=correlation_id)

    start_time = time.time()
    response = await call_next(request)
    elapsed_ms = int((time.time() - start_time) * 1000)

    logger.info(
        "http_request",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        latency_ms=elapsed_ms,
        correlation_id=correlation_id,
    )

    response.headers["X-Correlation-ID"] = correlation_id
    return response


# ─── Payload Size Guard ───────────────────────────────────────────

@app.middleware("http")
async def payload_size_guard(request: Request, call_next: Callable) -> Response:
    """Reject requests larger than 1MB (IMPLEMENTATION_CONTRACT.md §11)."""
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > 1_048_576:  # 1MB
        return JSONResponse(
            status_code=413,
            content={"error": "PAYLOAD_TOO_LARGE", "max_bytes": 1_048_576},
        )
    return await call_next(request)


# ─── Exception Handlers ───────────────────────────────────────────

@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    correlation_id = getattr(request.state, "correlation_id", "unknown")
    logger.error(
        "unhandled_exception",
        path=request.url.path,
        error=str(exc),
        correlation_id=correlation_id,
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected error occurred",
            "correlation_id": correlation_id,
        },
    )


# ─── Health Probes ────────────────────────────────────────────────

@app.get("/healthz", tags=["Health"])
async def health() -> dict:
    """Kubernetes liveness probe — returns 200 if process is alive."""
    return {"status": "ok", "version": "1.1.0"}


@app.get("/readyz", tags=["Health"])
async def readiness() -> dict:
    """Kubernetes readiness probe — verifies DB connectivity."""
    from app.database import async_session_factory
    from sqlalchemy import text
    try:
        async with async_session_factory() as session:
            await session.execute(text("SELECT 1"))
        return {"status": "ready", "db": "connected"}
    except Exception as exc:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "db": str(exc)},
        )


# ─── Routers ─────────────────────────────────────────────────────

from app.merchant.router import router as merchant_router
from app.journey.router import router as journey_router
from app.checkout.router import router as checkout_router
from app.benchmark.router import router as benchmark_router
from app.payment.webhooks import router as webhook_router
from app.buyer.router import router as buyer_router
from app.rescue.router import router as rescue_router
from app.acp.router import router as acp_router
from app.ap2.router import router as ap2_router

from app.commerce.router import router as commerce_router
from app.payment.test_credentials import router as test_credentials_router
from app.demo.router import router as demo_router

app.include_router(merchant_router)
app.include_router(journey_router)
app.include_router(checkout_router)
app.include_router(benchmark_router)
app.include_router(webhook_router)
app.include_router(buyer_router)
app.include_router(rescue_router)
app.include_router(acp_router)
app.include_router(ap2_router)
app.include_router(commerce_router)
app.include_router(test_credentials_router)
app.include_router(demo_router)


# ─── Capability Manifest (CTO #16) ───────────────────────────────

@app.get("/.well-known/agentready", tags=["Discovery"])
@app.get("/.well-known/agentready.json", tags=["Discovery"])
async def agentready_manifest() -> dict:
    """
    Machine-readable capability manifest for AI systems to discover
    merchant capabilities, protocol support, and tool tiers.
    """
    return {
        "merchant_id": "runfast-sports",
        "version": "1.0",
        "architecture_principle": "AI handles ambiguity. Deterministic software handles authority.",
        "capabilities": {
            "catalog_search": True,
            "inventory": True,
            "pricing": True,
            "checkout": True,
            "payment": True,
            "rescue": True,
            "audit_trail": True,
        },
        "actions": {
            "read": ["search_catalog", "check_inventory", "get_policy", "get_delivery_estimate"],
            "propose": ["propose_checkout", "propose_rescue_candidate"],
            "gated": ["complete_checkout", "execute_payment"],
            "internal_only": ["payment_execution", "audit_chain_write"],
        },
        "protocols": {
            "mcp": "internal",
            "acp": "experimental",
            "ap2": "experimental",
        },
        "rescue": {
            "max_attempts": 2,
            "max_candidates": 5,
            "hard_filter": ["budget_max", "budget_min", "size", "category", "quantity", "returnable", "delivery_max_days"],
            "soft_ranking": ["color", "brand", "price"],
        },
    }


logger.info("agentready_routes_registered")
