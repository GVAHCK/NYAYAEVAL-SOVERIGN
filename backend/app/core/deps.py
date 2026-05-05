"""FastAPI dependency injection — NO AUTH (prototype demo)."""

from __future__ import annotations

from typing import AsyncGenerator
from uuid import UUID

import structlog
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import (
    BidderNotFoundError,
    DecisionNotFoundError,
    TenderNotFoundError,
)
from app.models.db import get_session_factory

logger = structlog.get_logger(__name__)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async DB session with rollback-on-error."""
    factory = get_session_factory()
    async with factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


def get_redis(request: Request):
    """Get Redis client from app state."""
    redis = getattr(request.app.state, "redis", None)
    if redis is None:
        raise RuntimeError("Redis not initialized")
    return redis


def get_minio(request: Request):
    """Get MinIO client from app state."""
    minio = getattr(request.app.state, "minio", None)
    if minio is None:
        raise RuntimeError("MinIO not initialized")
    return minio


def get_faiss(request: Request):
    """Get FAISS index from app state."""
    return getattr(request.app.state, "faiss_index", None)


def get_llm_client():
    """Get singleton LLM client."""
    from app.llm.local_llm import get_llm_client as _get
    return _get()


async def get_tender_or_404(
    tender_id: UUID,
    session: AsyncSession = Depends(get_db),
):
    """Reusable dependency: fetch tender or raise 404."""
    from app.repositories.tender_repo import TenderRepository

    repo = TenderRepository(session)
    tender = await repo.get_by_id(tender_id)
    if tender is None:
        raise TenderNotFoundError(str(tender_id))
    return tender


async def get_bidder_or_404(
    bidder_id: UUID,
    session: AsyncSession = Depends(get_db),
):
    """Reusable dependency: fetch bidder or raise 404."""
    from app.repositories.bidder_repo import BidderRepository

    repo = BidderRepository(session)
    bidder = await repo.get_by_id(bidder_id)
    if bidder is None:
        raise BidderNotFoundError(str(bidder_id))
    return bidder


async def get_decision_or_404(
    decision_id: UUID,
    session: AsyncSession = Depends(get_db),
):
    """Reusable dependency: fetch decision or raise 404."""
    from app.repositories.bidder_repo import BidderRepository

    repo = BidderRepository(session)
    decision = await repo.get_decision_by_id(decision_id)
    if decision is None:
        raise DecisionNotFoundError(str(decision_id))
    return decision
