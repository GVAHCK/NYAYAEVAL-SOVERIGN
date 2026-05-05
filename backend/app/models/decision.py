"""Decision and AuditLog ORM models — NO FK to users table."""

from __future__ import annotations

import enum
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import (
    DateTime,
    Enum as PGEnum,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.db import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Verdict(str, enum.Enum):
    """Eligibility verdict for a bidder-criterion pair."""

    ELIGIBLE = "ELIGIBLE"
    NOT_ELIGIBLE = "NOT_ELIGIBLE"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    EXEMPT = "EXEMPT"


class RoutingAction(str, enum.Enum):
    """Confidence-based routing decision."""

    AUTO_COMMIT = "AUTO_COMMIT"
    HUMAN_REVIEW = "HUMAN_REVIEW"
    RESCAN_REQUEST = "RESCAN_REQUEST"
    AUTO_REJECT = "AUTO_REJECT"


class ReviewAction(str, enum.Enum):
    """Human reviewer action."""

    APPROVED = "APPROVED"
    OVERRIDDEN = "OVERRIDDEN"
    REJECTED = "REJECTED"


# Aliases used by seed.py
RoutingDecision = RoutingAction


class Decision(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Evaluation decision for a bidder-criterion pair."""

    __tablename__ = "decisions"

    tender_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tenders.id", ondelete="RESTRICT"),
        nullable=False,
    )
    bidder_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("bidders.id", ondelete="RESTRICT"),
        nullable=False,
    )
    criterion_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("criteria.id", ondelete="RESTRICT"),
        nullable=False,
    )
    verdict: Mapped[Verdict] = mapped_column(
        PGEnum(Verdict, name="verdict_type", create_type=True),
        nullable=False,
    )
    rule_applied: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    policy_applied: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    effective_threshold: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    fraud_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    routing: Mapped[RoutingAction] = mapped_column(
        PGEnum(RoutingAction, name="routing_action", create_type=True),
        nullable=False,
    )
    # Changed from FK to users.id → VARCHAR(100) nullable for demo
    reviewed_by: Mapped[Optional[str]] = mapped_column(
        String(100), nullable=True
    )
    review_action: Mapped[Optional[ReviewAction]] = mapped_column(
        PGEnum(ReviewAction, name="review_action_type", create_type=True),
        nullable=True,
    )
    review_justification: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        Index("ix_decisions_tender_id", "tender_id"),
        Index("ix_decisions_bidder_id", "bidder_id"),
        Index("ix_decisions_criterion_id", "criterion_id"),
        Index(
            "ix_decisions_review_queue",
            "routing",
            "reviewed_by",
            postgresql_where="routing = 'HUMAN_REVIEW' AND reviewed_by IS NULL",
        ),
    )


class AuditLog(Base, UUIDPrimaryKeyMixin):
    """Immutable audit record — NO updated_at (append-only)."""

    __tablename__ = "audit_log"

    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=True), nullable=False
    )
    actor_id: Mapped[str] = mapped_column(
        String(100), nullable=False
    )
    event: Mapped[str] = mapped_column(String(50), nullable=False)
    prev_state: Mapped[Optional[dict[str, Any]]] = mapped_column(
        JSONB, nullable=True
    )
    new_state: Mapped[Optional[dict[str, Any]]] = mapped_column(
        JSONB, nullable=True
    )
    justification: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # NO updated_at — this table is immutable
    # PostgreSQL trigger prevents UPDATE and DELETE

    __table_args__ = (
        Index("ix_audit_log_entity_id", "entity_id"),
        Index("ix_audit_log_event", "event"),
    )
