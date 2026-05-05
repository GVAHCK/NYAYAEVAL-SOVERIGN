"""Production middleware: RequestID, RateLimit, StructuredLogging."""

from __future__ import annotations

import time
from typing import Optional
from uuid import uuid4

import structlog
from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from jose import JWTError, jwt
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.types import ASGIApp

from app.core.config import get_settings

logger = structlog.get_logger(__name__)


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Inject UUID4 X-Request-ID on every request and response."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        request_id = request.headers.get("X-Request-ID", str(uuid4()))
        request.state.request_id = request_id
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Per-IP sliding window rate limiter using Redis ZADD+ZCOUNT+EXPIRE."""

    EXEMPT_PATHS: set[str] = {"/health", "/metrics", "/api/docs", "/openapi.json"}

    def __init__(self, app: ASGIApp, per_minute: int = 60) -> None:
        super().__init__(app)
        self.per_minute = per_minute

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if request.url.path in self.EXEMPT_PATHS:
            return await call_next(request)

        redis = getattr(request.app.state, "redis", None)
        if redis is None:
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        key = f"rl:{client_ip}"
        now = time.time()
        window_start = now - 60.0

        pipe = redis.pipeline(transaction=True)
        pipe.zremrangebyscore(key, 0, window_start)
        pipe.zadd(key, {str(now): now})
        pipe.zcard(key)
        pipe.expire(key, 120)
        results = await pipe.execute()

        request_count: int = results[2]

        if request_count > self.per_minute:
            retry_after = 60 - int(now - window_start)
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "type": "urn:nyayaeval:error:rate_limited",
                    "title": "RATE_LIMITED",
                    "status": 429,
                    "detail": f"Rate limit exceeded: {self.per_minute}/min",
                },
                headers={"Retry-After": str(max(retry_after, 1))},
            )

        return await call_next(request)


class StructuredLoggingMiddleware(BaseHTTPMiddleware):
    """Log every request with structured fields."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        request_id = getattr(request.state, "request_id", "unknown")
        actor_id = self._extract_actor_id(request)
        client_ip = request.client.host if request.client else "unknown"

        start = time.monotonic()
        response = await call_next(request)
        duration_ms = round((time.monotonic() - start) * 1000, 1)

        logger.info(
            "http_request",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=duration_ms,
            actor_id=actor_id,
            ip=client_ip,
        )
        return response

    @staticmethod
    def _extract_actor_id(request: Request) -> Optional[str]:
        """Extract actor_id — demo mode, no JWT."""
        return "demo"

