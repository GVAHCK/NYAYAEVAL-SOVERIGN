"""Review queue with Demo Reviewer — NO AUTH."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditEvent, write_audit
from app.core.deps import get_db
from app.core.task_runner import dispatch_task
from app.models.decision import ReviewAction, RoutingAction, Verdict
from app.repositories.bidder_repo import BidderRepository

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/review", tags=["Review"])


class ReviewQueueItem(BaseModel):
    id: str
    tender_id: str
    bidder_id: str
    bidder_name: str
    criterion_id: str
    criterion_text: str
    verdict: str
    rule_applied: Optional[str] = None
    policy_applied: Optional[str] = None
    effective_threshold: Optional[float] = None
    fraud_score: float
    routing: str
    created_at: str
    signed_doc_url: Optional[str] = None


class ReviewOverrideRequest(BaseModel):
    new_verdict: Verdict
    justification: str = Field(..., min_length=5, max_length=2000)


class ReviewRejectRequest(BaseModel):
    justification: str = Field(..., min_length=5, max_length=2000)


class ReviewApproveRequest(BaseModel):
    reviewer_name: str = "Demo Reviewer"


@router.get("/queue", response_model=List[ReviewQueueItem])
async def get_review_queue(
    tender_id: Optional[UUID] = None,
    limit: int = 50, offset: int = 0,
    session: AsyncSession = Depends(get_db),
) -> List[ReviewQueueItem]:
    from app.repositories.tender_repo import TenderRepository

    repo = BidderRepository(session)
    tr = TenderRepository(session)

    if tender_id:
        decisions = await repo.get_review_queue(tender_id)
    else:
        decisions = await repo.get_all_review_queue()

    items = []
    for d in decisions[offset:offset + limit]:
        criteria = await tr.get_criteria(d.tender_id)
        crit_text = next((c.text for c in criteria if c.id == d.criterion_id), "")

        bidder = await repo.get_by_id(d.bidder_id)
        bidder_name = bidder.name if bidder else "Unknown"

        items.append(ReviewQueueItem(
            id=str(d.id), tender_id=str(d.tender_id), bidder_id=str(d.bidder_id),
            bidder_name=bidder_name, criterion_id=str(d.criterion_id),
            criterion_text=crit_text, verdict=d.verdict.value,
            rule_applied=d.rule_applied, policy_applied=d.policy_applied,
            effective_threshold=d.effective_threshold, fraud_score=d.fraud_score,
            routing=d.routing.value, created_at=d.created_at.isoformat(),
        ))
    return items


@router.get("/{decision_id}", response_model=ReviewQueueItem)
async def get_decision_detail(
    decision_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> ReviewQueueItem:
    from app.repositories.tender_repo import TenderRepository

    repo = BidderRepository(session)
    d = await repo.get_decision_by_id(decision_id)
    if not d:
        raise HTTPException(404, "Decision not found")

    tr = TenderRepository(session)
    criteria = await tr.get_criteria(d.tender_id)
    crit_text = next((c.text for c in criteria if c.id == d.criterion_id), "")

    bidder = await repo.get_by_id(d.bidder_id)
    bidder_name = bidder.name if bidder else "Unknown"

    return ReviewQueueItem(
        id=str(d.id), tender_id=str(d.tender_id), bidder_id=str(d.bidder_id),
        bidder_name=bidder_name, criterion_id=str(d.criterion_id),
        criterion_text=crit_text, verdict=d.verdict.value,
        rule_applied=d.rule_applied, policy_applied=d.policy_applied,
        effective_threshold=d.effective_threshold, fraud_score=d.fraud_score,
        routing=d.routing.value, created_at=d.created_at.isoformat(),
    )


async def _check_queue_empty_and_trigger_report(
    tender_id: UUID, session: AsyncSession
) -> None:
    """If no more HUMAN_REVIEW items remain, trigger report generation."""
    repo = BidderRepository(session)
    remaining = await repo.get_review_queue(tender_id)
    if len(remaining) == 0:
        from app.workers.tasks import trigger_report
        dispatch_task(trigger_report, str(tender_id))
        logger.info("review_queue_empty_triggering_report", tender_id=str(tender_id))


DEMO_ACTOR_ID = "00000000-0000-0000-0000-000000000000"


@router.post("/{decision_id}/approve", status_code=200)
async def approve_decision(
    decision_id: UUID,
    body: Optional[ReviewApproveRequest] = None,
    session: AsyncSession = Depends(get_db),
) -> dict:
    reviewer_name = body.reviewer_name if body else "Demo Reviewer"

    repo = BidderRepository(session)
    d = await repo.get_decision_by_id(decision_id)
    if not d:
        raise HTTPException(404, "Not found")

    prev = {"verdict": d.verdict.value}
    d.reviewed_by = reviewer_name
    d.review_action = ReviewAction.APPROVED
    d.reviewed_at = datetime.now(timezone.utc)
    await session.commit()

    await write_audit(
        session, "decision", decision_id, UUID(DEMO_ACTOR_ID),
        AuditEvent.HUMAN_APPROVED, prev_state=prev,
        new_state={"verdict": d.verdict.value, "action": "APPROVED", "reviewer": reviewer_name},
    )

    await _check_queue_empty_and_trigger_report(d.tender_id, session)
    return {"message": "Approved", "decision_id": str(decision_id), "reviewer": reviewer_name}


@router.post("/{decision_id}/override", status_code=200)
async def override_decision(
    decision_id: UUID, body: ReviewOverrideRequest,
    session: AsyncSession = Depends(get_db),
) -> dict:
    repo = BidderRepository(session)
    d = await repo.get_decision_by_id(decision_id)
    if not d:
        raise HTTPException(404, "Not found")

    prev = {"verdict": d.verdict.value}
    d.verdict = body.new_verdict
    d.reviewed_by = "Demo Reviewer"
    d.review_action = ReviewAction.OVERRIDDEN
    d.review_justification = body.justification
    d.reviewed_at = datetime.now(timezone.utc)
    await session.commit()

    await write_audit(
        session, "decision", decision_id, UUID(DEMO_ACTOR_ID),
        AuditEvent.HUMAN_OVERRIDDEN, prev_state=prev,
        new_state={"verdict": body.new_verdict.value, "action": "OVERRIDDEN"},
        justification=body.justification,
    )

    await _check_queue_empty_and_trigger_report(d.tender_id, session)
    return {"message": "Overridden", "decision_id": str(decision_id)}


@router.post("/{decision_id}/reject", status_code=200)
async def reject_decision(
    decision_id: UUID, body: ReviewRejectRequest,
    session: AsyncSession = Depends(get_db),
) -> dict:
    repo = BidderRepository(session)
    d = await repo.get_decision_by_id(decision_id)
    if not d:
        raise HTTPException(404, "Not found")

    prev = {"verdict": d.verdict.value}
    d.verdict = Verdict.NOT_ELIGIBLE
    d.reviewed_by = "Demo Reviewer"
    d.review_action = ReviewAction.REJECTED
    d.review_justification = body.justification
    d.reviewed_at = datetime.now(timezone.utc)
    await session.commit()

    await write_audit(
        session, "decision", decision_id, UUID(DEMO_ACTOR_ID),
        AuditEvent.HUMAN_REJECTED, prev_state=prev,
        new_state={"verdict": "NOT_ELIGIBLE", "action": "REJECTED"},
        justification=body.justification,
    )

    await _check_queue_empty_and_trigger_report(d.tender_id, session)
    return {"message": "Rejected", "decision_id": str(decision_id)}
