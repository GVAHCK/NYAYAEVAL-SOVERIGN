"""Async SQLAlchemy 2.0 engine, session factory, and declarative base.

Supports both PostgreSQL (asyncpg) and SQLite (aiosqlite) backends.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import AsyncGenerator
from uuid import uuid4

from sqlalchemy import Column, DateTime, MetaData, String
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.config import get_settings

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def _uuid_column_type():
    """Return a UUID-compatible column type based on the configured database.

    Uses the native PostgreSQL UUID type when available, otherwise falls back
    to a plain String(36) for SQLite / other databases.
    """
    settings = get_settings()
    if "sqlite" in settings.db.DATABASE_URL:
        return String(36)
    else:
        from sqlalchemy.dialects.postgresql import UUID as PG_UUID
        return PG_UUID(as_uuid=True)


class Base(DeclarativeBase):
    """Declarative base with naming conventions."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class TimestampMixin:
    """Mixin adding created_at and updated_at columns."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class UUIDPrimaryKeyMixin:
    """Mixin adding UUID primary key."""

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )


def get_engine():
    """Create async engine from settings."""
    settings = get_settings()
    db_url = settings.db.DATABASE_URL

    if "sqlite" in db_url:
        return create_async_engine(
            db_url,
            echo=settings.ENVIRONMENT == "development",
        )

    return create_async_engine(
        db_url,
        pool_size=settings.db.DB_POOL_SIZE,
        max_overflow=settings.db.DB_MAX_OVERFLOW,
        pool_timeout=settings.db.DB_POOL_TIMEOUT,
        echo=settings.ENVIRONMENT == "development",
    )


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Create async session factory."""
    engine = get_engine()
    return async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async session with proper cleanup."""
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
