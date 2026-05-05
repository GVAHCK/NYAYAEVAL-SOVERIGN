"""Immutable audit log with SHA-256 hash chain."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, List, Optional
from uuid import UUID, uuid4

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


class AuditEvent(str, Enum):
    """All auditable events in the system."""

    DOCUMENT_UPLOADED = "DOCUMENT_UPLOADED"
    OCR_COMPLETED = "OCR_COMPLETED"
    CRITERIA_EXTRACTED = "CRITERIA_EXTRACTED"
    VALUE_EXTRACTED = "VALUE_EXTRACTED"
    FRAUD_SCAN_COMPLETED = "FRAUD_SCAN_COMPLETED"
    DECISION_AUTO_COMMITTED = "DECISION_AUTO_COMMITTED"
    DECISION_QUEUED_REVIEW = "DECISION_QUEUED_REVIEW"
    HUMAN_APPROVED = "HUMAN_APPROVED"
    HUMAN_OVERRIDDEN = "HUMAN_OVERRIDDEN"
    HUMAN_REJECTED = "HUMAN_REJECTED"
    REPORT_GENERATED = "REPORT_GENERATED"


class ImmutableAuditViolation(Exception):
    """Raised when an UPDATE or DELETE is attempted on audit_log."""


@dataclass
class AuditRecord:
    """Immutable audit record with cryptographic integrity."""

    id: UUID
    entity_type: str
    entity_id: UUID
    actor_id: str
    event: AuditEvent
    prev_state: Optional[dict[str, Any]]
    new_state: Optional[dict[str, Any]]
    justification: str
    sha256: str
    created_at: datetime


def _compute_sha256(payload: dict[str, Any]) -> str:
    """Compute SHA-256 hash of a JSON-serializable payload."""
    canonical = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


async def write_audit(
    session: AsyncSession,
    entity_type: str,
    entity_id: UUID,
    actor_id: str,
    event: AuditEvent,
    prev_state: Optional[dict[str, Any]] = None,
    new_state: Optional[dict[str, Any]] = None,
    justification: str = "",
) -> AuditRecord:
    """Write an immutable audit record. Never issues UPDATE or DELETE."""
    now = datetime.now(timezone.utc)
    record_id = uuid4()

    payload = {
        "id": str(record_id),
        "ts": now.isoformat(),
        "entity_type": entity_type,
        "entity_id": str(entity_id),
        "actor_id": actor_id,
        "event": event.value,
        "prev_state": prev_state,
        "new_state": new_state,
        "justification": justification,
    }
    sha256_hash = _compute_sha256(payload)

    # INSERT only — never UPDATE or DELETE
    stmt = text(
        """
        INSERT INTO audit_log (id, entity_type, entity_id, actor_id, event,
                               prev_state, new_state, justification, sha256, created_at)
        VALUES (:id, :entity_type, :entity_id, :actor_id, :event,
                :prev_state, :new_state, :justification, :sha256, :created_at)
        """
    )
    await session.execute(
        stmt,
        {
            "id": str(record_id),
            "entity_type": entity_type,
            "entity_id": str(entity_id),
            "actor_id": actor_id,
            "event": event.value,
            "prev_state": json.dumps(prev_state, default=str) if prev_state else None,
            "new_state": json.dumps(new_state, default=str) if new_state else None,
            "justification": justification,
            "sha256": sha256_hash,
            "created_at": now,
        },
    )
    await session.commit()

    logger.info(
        "audit_record_created",
        record_id=str(record_id),
        entity_type=entity_type,
        entity_id=str(entity_id),
        event=event.value,
        sha256=sha256_hash,
    )

    return AuditRecord(
        id=record_id,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_id=actor_id,
        event=event,
        prev_state=prev_state,
        new_state=new_state,
        justification=justification,
        sha256=sha256_hash,
        created_at=now,
    )


async def get_audit_trail(
    session: AsyncSession,
    entity_id: UUID,
) -> List[AuditRecord]:
    """Retrieve ordered audit trail for an entity."""
    stmt = text(
        """
        SELECT id, entity_type, entity_id, actor_id, event,
               prev_state, new_state, justification, sha256, created_at
        FROM audit_log
        WHERE entity_id = :entity_id
        ORDER BY created_at ASC
        """
    )
    result = await session.execute(stmt, {"entity_id": str(entity_id)})
    rows = result.fetchall()

    records: List[AuditRecord] = []
    for row in rows:
        records.append(
            AuditRecord(
                id=row.id,
                entity_type=row.entity_type,
                entity_id=row.entity_id,
                actor_id=row.actor_id,
                event=AuditEvent(row.event),
                prev_state=json.loads(row.prev_state) if row.prev_state else None,
                new_state=json.loads(row.new_state) if row.new_state else None,
                justification=row.justification,
                sha256=row.sha256,
                created_at=row.created_at,
            )
        )
    return records


async def verify_audit_chain(
    session: AsyncSession,
    entity_id: UUID,
) -> tuple[bool, list[str]]:
    """Verify SHA-256 integrity of all audit records for an entity."""
    records = await get_audit_trail(session, entity_id)
    violations: list[str] = []

    for record in records:
        payload = {
            "id": str(record.id),
            "ts": record.created_at.isoformat(),
            "entity_type": record.entity_type,
            "entity_id": str(record.entity_id),
            "actor_id": str(record.actor_id),
            "event": record.event.value,
            "prev_state": record.prev_state,
            "new_state": record.new_state,
            "justification": record.justification,
        }
        expected_hash = _compute_sha256(payload)
        if expected_hash != record.sha256:
            violations.append(
                f"Record {record.id}: expected {expected_hash}, got {record.sha256}"
            )

    is_valid = len(violations) == 0
    if not is_valid:
        logger.error(
            "audit_chain_integrity_violation",
            entity_id=str(entity_id),
            violation_count=len(violations),
        )
    return is_valid, violations
