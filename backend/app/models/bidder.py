"""Bidder, BidderDocument, and Extraction ORM models."""

from __future__ import annotations

import enum
from datetime import datetime, timezone
from typing import Any, List, Optional
from uuid import uuid4

from sqlalchemy import (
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


class OrgType(str, enum.Enum):
    """Bidder organization classification."""

    GENERAL = "GENERAL"
    MSE = "MSE"
    STARTUP = "STARTUP"
    WOMEN_SHG = "WOMEN_SHG"


class DocType(str, enum.Enum):
    """Bidder document classification."""

    FINANCIAL = "FINANCIAL"
    CERT = "CERT"
    EXPERIENCE = "EXPERIENCE"
    LEGAL = "LEGAL"
    OTHER = "OTHER"


class DocumentStatus(str, enum.Enum):
    """Document processing status."""

    UPLOADED = "UPLOADED"
    SCANNING = "SCANNING"
    OCR_PROCESSING = "OCR_PROCESSING"
    PROCESSED = "PROCESSED"
    FAILED = "FAILED"


class Bidder(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Entity submitting bid against a tender."""

    __tablename__ = "bidders"

    tender_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tenders.id", ondelete="RESTRICT"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    registration_number: Mapped[Optional[str]] = mapped_column(
        String(100), nullable=True
    )
    org_type: Mapped[OrgType] = mapped_column(
        PGEnum(OrgType, name="org_type", create_type=True),
        default=OrgType.GENERAL,
        nullable=False,
    )
    dpiit_cert_number: Mapped[Optional[str]] = mapped_column(
        String(100), nullable=True
    )

    # Relationships
    tender: Mapped["Tender"] = relationship("Tender", back_populates="bidders")
    documents: Mapped[List["BidderDocument"]] = relationship(
        "BidderDocument", back_populates="bidder", cascade="all, delete-orphan"
    )

    __table_args__ = (Index("ix_bidders_tender_id", "tender_id"),)


class BidderDocument(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Uploaded document associated with a bidder."""

    __tablename__ = "bidder_documents"

    bidder_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("bidders.id", ondelete="RESTRICT"),
        nullable=False,
    )
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(500), nullable=False)
    doc_type: Mapped[DocType] = mapped_column(
        PGEnum(DocType, name="doc_type", create_type=True),
        default=DocType.OTHER,
        nullable=False,
    )
    ocr_quality: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ocr_text_path: Mapped[Optional[str]] = mapped_column(
        String(1000), nullable=True
    )
    status: Mapped[DocumentStatus] = mapped_column(
        PGEnum(DocumentStatus, name="document_status", create_type=True),
        default=DocumentStatus.UPLOADED,
        nullable=False,
    )

    # Relationships
    bidder: Mapped["Bidder"] = relationship(
        "Bidder", back_populates="documents"
    )
    extractions: Mapped[List["Extraction"]] = relationship(
        "Extraction", back_populates="document", cascade="all, delete-orphan"
    )

    __table_args__ = (Index("ix_bidder_documents_bidder_id", "bidder_id"),)


class Extraction(Base, UUIDPrimaryKeyMixin):
    """Extracted value for a specific criterion from a bidder document."""

    __tablename__ = "extractions"

    doc_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("bidder_documents.id", ondelete="RESTRICT"),
        nullable=False,
    )
    criterion_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("criteria.id", ondelete="RESTRICT"),
        nullable=False,
    )
    raw_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    normalized_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence_l1: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    confidence_l2: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    confidence_l3: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    bbox_page: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    bbox_coords: Mapped[Optional[dict[str, Any]]] = mapped_column(
        JSONB, nullable=True
    )
    extracted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    document: Mapped["BidderDocument"] = relationship(
        "BidderDocument", back_populates="extractions"
    )

    __table_args__ = (
        Index("ix_extractions_doc_id", "doc_id"),
        Index("ix_extractions_criterion_id", "criterion_id"),
    )


# Ensure Tender can resolve forward ref
from app.models.tender import Tender  # noqa: E402
