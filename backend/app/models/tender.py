"""Tender and Criterion ORM models."""

from __future__ import annotations

import enum
from datetime import datetime, timezone
from typing import Any, List, Optional
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as PGEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.db import Base, TimestampMixin, UUIDPrimaryKeyMixin


class TenderStatus(str, enum.Enum):
    """Tender processing lifecycle."""

    UPLOADED = "UPLOADED"
    PROCESSING = "PROCESSING"
    READY = "READY"
    EVALUATING = "EVALUATING"
    COMPLETE = "COMPLETE"


class CriterionType(str, enum.Enum):
    """Classification of tender criteria."""

    NUMERIC_GTE = "NUMERIC_GTE"
    NUMERIC_LTE = "NUMERIC_LTE"
    NUMERIC_RANGE = "NUMERIC_RANGE"
    BOOLEAN = "BOOLEAN"
    DATE_AFTER = "DATE_AFTER"
    DATE_WITHIN = "DATE_WITHIN"
    CATEGORICAL = "CATEGORICAL"
    TEXT_PRESENCE = "TEXT_PRESENCE"


class Tender(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Government procurement tender."""

    __tablename__ = "tenders"

    name: Mapped[str] = mapped_column(String(500), nullable=False)
    reference_number: Mapped[str] = mapped_column(
        String(100), nullable=False, unique=True
    )
    department: Mapped[str] = mapped_column(String(300), nullable=False)
    upload_ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    encrypted_path: Mapped[str] = mapped_column(
        String(1000), nullable=False, default="pending"
    )
    status: Mapped[TenderStatus] = mapped_column(
        PGEnum(TenderStatus, name="tender_status", create_type=True),
        default=TenderStatus.UPLOADED,
        nullable=False,
    )
    officer_id: Mapped[str] = mapped_column(
        String(100), nullable=False, default="demo-officer"
    )

    # Relationships
    criteria: Mapped[List["Criterion"]] = relationship(
        "Criterion", back_populates="tender", cascade="all, delete-orphan"
    )
    bidders: Mapped[List["Bidder"]] = relationship(
        "Bidder", back_populates="tender", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_tenders_status", "status"),
        Index("ix_tenders_officer_id", "officer_id"),
    )


class Criterion(Base, UUIDPrimaryKeyMixin):
    """Extracted eligibility criterion from a tender."""

    __tablename__ = "criteria"

    tender_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tenders.id", ondelete="RESTRICT"),
        nullable=False,
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[CriterionType] = mapped_column(
        PGEnum(CriterionType, name="criterion_type", create_type=True),
        nullable=False,
    )
    comparator: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    threshold_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    threshold_unit: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    mandatory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source_page: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source_bbox: Mapped[Optional[dict[str, Any]]] = mapped_column(
        JSONB, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    tender: Mapped["Tender"] = relationship("Tender", back_populates="criteria")

    __table_args__ = (Index("ix_criteria_tender_id", "tender_id"),)


# Forward reference for Bidder (defined in bidder.py)
from app.models.bidder import Bidder  # noqa: E402
