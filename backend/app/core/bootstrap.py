"""FastAPI lifespan bootstrap: env validation, DB, Redis, MinIO, FAISS, LLM.

Supports graceful degradation for local development without Docker services.
"""

from __future__ import annotations

import os
import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI

from app.core.config import get_settings

logger = structlog.get_logger(__name__)


def validate_env() -> None:
    """Check required environment variables — relaxed in development mode."""
    settings = get_settings()
    env = os.getenv("ENVIRONMENT", settings.ENVIRONMENT)

    if env == "production":
        checks = {
            "DATABASE_URL": settings.db.DATABASE_URL,
            "REDIS_URL": settings.redis.REDIS_URL,
            "MINIO_ENDPOINT": settings.minio.MINIO_ENDPOINT,
            "MINIO_ACCESS_KEY": settings.minio.MINIO_ACCESS_KEY,
            "MINIO_SECRET_KEY": settings.minio.MINIO_SECRET_KEY,
        }
        missing = [k for k, v in checks.items() if not v or v.startswith("changeme")]
        if missing:
            from app.core.exceptions import MissingConfigError
            raise MissingConfigError(missing)

    logger.info("env_validation_passed", environment=env)


async def init_db(app: FastAPI) -> None:
    """Initialise the database engine and run migrations if possible."""
    settings = get_settings()
    db_url = settings.db.DATABASE_URL

    # --- SQLite path: auto-create tables from models ------------------
    if "sqlite" in db_url:
        from sqlalchemy.ext.asyncio import create_async_engine
        from app.models.db import Base
        # Import all models so Base.metadata knows about all tables
        from app.models import bidder as bidder_models  # noqa: F401
        from app.models import decision as decision_models  # noqa: F401
        from app.models import tender as tender_models  # noqa: F401

        engine = create_async_engine(db_url, echo=(settings.ENVIRONMENT == "development"))
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        app.state.db_engine = engine
        logger.info("sqlite_database_ready", url=db_url)
        return

    # --- PostgreSQL path: Alembic migrations --------------------------
    try:
        from alembic.config import Config
        from alembic import command

        alembic_cfg = Config("alembic.ini")
        command.upgrade(alembic_cfg, "head")
        logger.info("alembic_migration_completed")
    except FileNotFoundError:
        logger.warning("alembic_ini_not_found_skipping_migration")
    except Exception as exc:
        logger.warning("alembic_migration_skipped", error=str(exc))

    from app.models.db import get_engine

    engine = get_engine()
    app.state.db_engine = engine
    logger.info("database_engine_created")


async def init_redis(app: FastAPI) -> None:
    """Create async Redis connection pool — skip if Redis is not reachable."""
    try:
        import redis.asyncio as aioredis

        settings = get_settings()
        redis_client = aioredis.from_url(
            settings.redis.REDIS_URL,
            decode_responses=True,
            max_connections=20,
            socket_connect_timeout=3,
        )

        pong = await redis_client.ping()
        if not pong:
            raise ConnectionError("Redis PING failed")

        app.state.redis = redis_client
        logger.info("redis_connected", url=settings.redis.REDIS_URL.split("@")[-1])
    except Exception as exc:
        logger.info("redis_unavailable_local_mode", error=str(exc))
        app.state.redis = None


async def init_minio(app: FastAPI) -> None:
    """Initialize MinIO client — skip if MinIO is not reachable."""
    try:
        from minio import Minio

        settings = get_settings()
        client = Minio(
            settings.minio.MINIO_ENDPOINT,
            access_key=settings.minio.MINIO_ACCESS_KEY,
            secret_key=settings.minio.MINIO_SECRET_KEY,
            secure=settings.minio.MINIO_USE_SSL,
        )

        # Quick connectivity test
        client.list_buckets()

        buckets = [
            settings.minio.MINIO_BUCKET_DOCS,
            settings.minio.MINIO_BUCKET_REPORTS,
            settings.minio.MINIO_BUCKET_TEXT,
            "nyayaeval-system",
        ]

        for bucket in buckets:
            if not client.bucket_exists(bucket):
                client.make_bucket(bucket)
                logger.info("minio_bucket_created", bucket=bucket)

        app.state.minio = client
        logger.info("minio_initialized", endpoint=settings.minio.MINIO_ENDPOINT)
    except Exception as exc:
        logger.info("minio_unavailable_local_mode", error=str(exc))
        app.state.minio = None


async def init_faiss(app: FastAPI) -> None:
    """Load or create FAISS IndexFlatIP for document similarity."""
    try:
        import faiss
        import numpy as np

        settings = get_settings()
        dim = int(os.getenv("FAISS_DIM", "384"))

        minio_client = getattr(app.state, "minio", None)
        index = None

        if minio_client:
            try:
                import tempfile

                tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".index")
                minio_client.fget_object("nyayaeval-system", "faiss.index", tmp.name)
                index = faiss.read_index(tmp.name)
                os.unlink(tmp.name)
                logger.info("faiss_index_loaded_from_minio", vectors=index.ntotal)
            except Exception:
                pass

        if index is None:
            index = faiss.IndexFlatIP(dim)
            logger.info("faiss_index_created", dim=dim)

        app.state.faiss_index = index
    except ImportError:
        logger.info("faiss_not_available_local_mode")
        app.state.faiss_index = None


async def init_llm(app: FastAPI) -> None:
    """Warm up the LLM client singleton."""
    try:
        start = time.monotonic()
        from app.llm.local_llm import get_llm_client

        client = get_llm_client()
        elapsed_ms = round((time.monotonic() - start) * 1000, 1)
        app.state.llm_client = client
        logger.info("llm_loaded", latency_ms=elapsed_ms)
    except Exception as exc:
        logger.info("llm_load_skipped_local_mode", error=str(exc))
        app.state.llm_client = None


async def init_celery() -> None:
    """Verify Celery broker is reachable — skip on failure."""
    try:
        from app.core.celery_app import celery_app

        inspector = celery_app.control.inspect(timeout=2)
        active = inspector.active()
        worker_count = len(active) if active else 0
        logger.info("celery_broker_verified", workers=worker_count)
    except Exception as exc:
        logger.info("celery_broker_check_skipped_local_mode", error=str(exc))


async def shutdown_services(app: FastAPI) -> None:
    """Clean shutdown of all services."""
    redis = getattr(app.state, "redis", None)
    if redis:
        await redis.close()
        logger.info("redis_disconnected")

    faiss_index = getattr(app.state, "faiss_index", None)
    minio_client = getattr(app.state, "minio", None)
    if faiss_index and minio_client and faiss_index.ntotal > 0:
        try:
            import faiss
            import tempfile

            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".index")
            faiss.write_index(faiss_index, tmp.name)
            minio_client.fput_object(
                "nyayaeval-system", "faiss.index", tmp.name
            )
            os.unlink(tmp.name)
            logger.info("faiss_index_saved_to_minio", vectors=faiss_index.ntotal)
        except Exception as exc:
            logger.warning("faiss_save_failed", error=str(exc))

    engine = getattr(app.state, "db_engine", None)
    if engine:
        await engine.dispose()
        logger.info("database_engine_disposed")


@asynccontextmanager
async def bootstrap_lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan: startup bootstrap and graceful shutdown."""
    logger.info("bootstrap_starting")

    validate_env()
    await init_db(app)
    await init_redis(app)
    await init_minio(app)
    await init_faiss(app)
    await init_llm(app)
    await init_celery()

    logger.info("bootstrap_complete_accepting_requests")

    yield

    logger.info("shutdown_starting")
    await shutdown_services(app)
    logger.info("shutdown_complete")
