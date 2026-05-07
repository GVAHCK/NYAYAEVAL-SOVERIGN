"""Audit trail query and hash chain verification endpoints — NO AUTH."""

from __future__ import annotations

from typing import List, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import get_audit_trail, verify_audit_chain
from app.core.deps import get_db
from app.models.decision import AuditLog

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/audit", tags=["Audit"])


class AuditRecordResponse(BaseModel):
    """Response body for an audit record."""
    id: str
    entity_type: str
    entity_id: str
    actor_id: str
    event: str
    prev_state: Optional[dict] = None
    new_state: Optional[dict] = None
    justification: str
    sha256: str
    created_at: str


class AuditTrailResponse(BaseModel):
    """Response body for an entity's audit trail."""
    entity_id: str
    records: List[AuditRecordResponse]
    integrity_valid: bool
    integrity_violations: List[str]


def _audit_record_response(record: AuditLog) -> AuditRecordResponse:
    return AuditRecordResponse(
        id=str(record.id),
        entity_type=record.entity_type,
        entity_id=str(record.entity_id),
        actor_id=str(record.actor_id),
        event=record.event,
        prev_state=record.prev_state,
        new_state=record.new_state,
        justification=record.justification,
        sha256=record.sha256,
        created_at=record.created_at.isoformat(),
    )


@router.get("/all", response_model=List[AuditRecordResponse])
async def get_all_audit_records(
    limit: int = 100,
    session: AsyncSession = Depends(get_db),
) -> List[AuditRecordResponse]:
    """Recent audit records across all demo entities."""
    from sqlalchemy import select

    result = await session.execute(
        select(AuditLog)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
    )
    return [_audit_record_response(record) for record in result.scalars().all()]


@router.get("/{entity_id}", response_model=AuditTrailResponse)
async def get_entity_audit(
    entity_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> AuditTrailResponse:
    """Full audit trail for an entity with hash chain verification."""
    records = await get_audit_trail(session, entity_id)
    is_valid, violations = await verify_audit_chain(session, entity_id)

    if not is_valid:
        logger.error(
            "audit_integrity_violation_detected",
            entity_id=str(entity_id),
            violations=len(violations),
        )

    return AuditTrailResponse(
        entity_id=str(entity_id),
        records=[
            _audit_record_response(r)
            for r in records
        ],
        integrity_valid=is_valid,
        integrity_violations=violations,
    )


@router.get("/tender/{tender_id}", response_model=List[AuditRecordResponse])
async def get_tender_audit(
    tender_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> List[AuditRecordResponse]:
    """All audit events for a tender (all entities)."""
    from sqlalchemy import text

    stmt = text(
        """
        SELECT id, entity_type, entity_id, actor_id, event,
               prev_state, new_state, justification, sha256, created_at
        FROM audit_log
        WHERE entity_id = :tender_id
           OR entity_id IN (
               SELECT id FROM decisions WHERE tender_id = :tender_id
           )
           OR entity_id IN (
               SELECT bd.id FROM bidder_documents bd
               JOIN bidders b ON bd.bidder_id = b.id
               WHERE b.tender_id = :tender_id
           )
        ORDER BY created_at ASC
        """
    )
    result = await session.execute(stmt, {"tender_id": tender_id})
    rows = result.fetchall()

    import json

    return [
        AuditRecordResponse(
            id=str(row.id),
            entity_type=row.entity_type,
            entity_id=str(row.entity_id),
            actor_id=str(row.actor_id),
            event=row.event,
            prev_state=json.loads(row.prev_state) if row.prev_state else None,
            new_state=json.loads(row.new_state) if row.new_state else None,
            justification=row.justification,
            sha256=row.sha256,
            created_at=row.created_at.isoformat(),
        )
        for row in rows
    ]
