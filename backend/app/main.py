"""NyayaEval Sovereign — FastAPI application entry point (NO AUTH — prototype demo)."""

from __future__ import annotations

import os
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.core.bootstrap import bootstrap_lifespan
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.middleware import (
    RateLimitMiddleware,
    RequestIDMiddleware,
    StructuredLoggingMiddleware,
)

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer(),
    ],
    logger_factory=structlog.PrintLoggerFactory(),
)

settings = get_settings()

app = FastAPI(
    title="NyayaEval Sovereign",
    version=settings.APP_VERSION,
    description="AI-powered air-gapped procurement evaluation platform",
    lifespan=bootstrap_lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# ── Middleware (order matters: outermost first) ──

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

rate_limit = int(os.getenv("RATE_LIMIT_PER_MINUTE", "120"))
app.add_middleware(StructuredLoggingMiddleware)
app.add_middleware(RateLimitMiddleware, per_minute=rate_limit)
app.add_middleware(RequestIDMiddleware)

# ── Exception Handlers ──

register_exception_handlers(app)

# ── Routers (NO auth router) ──

from app.routers import audit, bidders, reports, review, tenders  # noqa: E402
from app.api.websocket import router as ws_router  # noqa: E402

app.include_router(tenders.router, prefix="/api/v1")
app.include_router(bidders.router, prefix="/api/v1")
app.include_router(review.router, prefix="/api/v1")
app.include_router(reports.router, prefix="/api/v1")
app.include_router(audit.router, prefix="/api/v1")
app.include_router(ws_router)


# ── Health Check ──

@app.get("/health", tags=["System"])
@app.get("/api/v1/health", tags=["System"])
async def health_check(request: Request) -> dict:
    """Health check endpoint used by Docker healthcheck."""
    checks: dict = {"status": "ok", "version": settings.APP_VERSION}

    # DB check
    try:
        from app.models.db import get_session_factory
        async with get_session_factory()() as s:
            from sqlalchemy import text
            await s.execute(text("SELECT 1"))
        checks["db"] = "ok"
    except Exception as e:
        checks["db"] = f"error: {str(e)[:50]}"
        checks["status"] = "degraded"

    # Redis check
    redis = getattr(request.app.state, "redis", None)
    if redis:
        try:
            await redis.ping()
            checks["redis"] = "ok"
        except Exception:
            checks["redis"] = "error"
            checks["status"] = "degraded"
    else:
        checks["redis"] = "not_initialized"

    # MinIO check
    minio = getattr(request.app.state, "minio", None)
    if minio:
        try:
            minio.list_buckets()
            checks["minio"] = "ok"
        except Exception:
            checks["minio"] = "error"
            checks["status"] = "degraded"
    else:
        checks["minio"] = "not_initialized"

    # LLM check
    llm = getattr(request.app.state, "llm_client", None)
    checks["llm"] = "loaded" if llm else "not_loaded"

    return checks
