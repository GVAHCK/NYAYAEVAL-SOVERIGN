"""Report generation and download endpoints — NO AUTH."""

from __future__ import annotations

from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db
from app.services.report import ReportService

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/reports", tags=["Reports"])


async def _build_report_context(
    tender_id: UUID, session: AsyncSession
) -> dict:
    """Build report context from database."""
    from sqlalchemy import select

    from app.models.decision import AuditLog
    from app.repositories.tender_repo import TenderRepository
    from app.repositories.bidder_repo import BidderRepository

    tender_repo = TenderRepository(session)
    bidder_repo = BidderRepository(session)

    tender = await tender_repo.get_by_id(tender_id)
    if tender is None:
        raise HTTPException(status_code=404, detail="Tender not found")

    criteria = await tender_repo.get_criteria(tender_id)
    bidders = await bidder_repo.list_by_tender(tender_id)
    decisions = await bidder_repo.get_decisions(tender_id)
    audit_result = await session.execute(
        select(AuditLog)
        .where(AuditLog.entity_id == str(tender_id))
        .order_by(AuditLog.created_at)
    )
    audit_rows = list(audit_result.scalars().all())

    criteria_by_id = {str(c.id): c for c in criteria}
    bidders_by_id = {str(b.id): b for b in bidders}
    extracted_by_pair = {}
    for bidder in bidders:
        for extraction in await bidder_repo.get_extractions_by_bidder(UUID(str(bidder.id))):
            extracted_by_pair[(str(bidder.id), str(extraction.criterion_id))] = extraction

    decision_rows = []
    for decision in decisions:
        bidder = bidders_by_id.get(str(decision.bidder_id))
        criterion = criteria_by_id.get(str(decision.criterion_id))
        extraction = extracted_by_pair.get((str(decision.bidder_id), str(decision.criterion_id)))
        decision_rows.append(
            {
                "id": str(decision.id),
                "bidder_id": str(decision.bidder_id),
                "bidder_name": bidder.name if bidder else "Unknown bidder",
                "criterion_id": str(decision.criterion_id),
                "criterion_text": criterion.text if criterion else "Unknown criterion",
                "mandatory": criterion.mandatory if criterion else True,
                "verdict": decision.verdict.value,
                "rule_applied": decision.rule_applied,
                "policy_applied": decision.policy_applied,
                "effective_threshold": decision.effective_threshold,
                "extracted_value": extraction.raw_value if extraction else None,
                "normalized_value": extraction.normalized_value if extraction else None,
                "confidence_l1": extraction.confidence_l1 if extraction else None,
                "confidence_l2": extraction.confidence_l2 if extraction else None,
                "confidence_l3": extraction.confidence_l3 if extraction else None,
                "fraud_score": decision.fraud_score,
                "routing": decision.routing.value,
            }
        )

    bidder_rows = []
    for bidder in bidders:
        bidder_decisions = [d for d in decision_rows if d["bidder_id"] == str(bidder.id)]
        mandatory_failures = [
            d for d in bidder_decisions
            if d["mandatory"] and d["verdict"] in {"NOT_ELIGIBLE", "NEEDS_REVIEW"}
        ]
        bidder_rows.append(
            {
                "id": str(bidder.id),
                "name": bidder.name,
                "org_type": bidder.org_type.value,
                "registration_number": bidder.registration_number,
                "dpiit_cert_number": bidder.dpiit_cert_number,
                "overall_status": "RESPONSIVE" if not mandatory_failures else "NON-RESPONSIVE",
                "pending_review_count": sum(1 for d in bidder_decisions if d["routing"] == "HUMAN_REVIEW"),
                "max_fraud_score": max((d["fraud_score"] for d in bidder_decisions), default=0.0),
            }
        )

    fraud_flags = [
        {
            "rule_id": "FRAUD-SCORE-THRESHOLD",
            "name": "Manual review risk score",
            "severity": "high" if row["fraud_score"] >= 0.7 else "medium",
            "bidder_name": row["bidder_name"],
            "criterion_text": row["criterion_text"],
            "evidence": f"{row['bidder_name']} has fraud/risk score {row['fraud_score']:.2f} for {row['criterion_text']}.",
            "created_at": row["id"],
        }
        for row in decision_rows
        if row["fraud_score"] >= 0.4 or row["routing"] == "HUMAN_REVIEW"
    ]

    return {
        "tender_data": {
            "id": str(tender.id),
            "name": tender.name,
            "reference_number": tender.reference_number,
            "department": tender.department,
            "status": tender.status.value,
        },
        "bidders": bidder_rows,
        "criteria": [
            {
                "id": str(c.id),
                "text": c.text,
                "type": c.type.value,
                "mandatory": c.mandatory,
                "threshold_value": c.threshold_value,
            }
            for c in criteria
        ],
        "decisions": decision_rows,
        "fraud_flags": fraud_flags,
        "audit_trail": [
            {
                "id": str(record.id),
                "created_at": record.created_at.isoformat(),
                "event": record.event,
                "actor_id": record.actor_id,
                "entity_id": record.entity_id,
                "justification": record.justification,
                "sha256": record.sha256,
            }
            for record in audit_rows
        ],
    }


@router.get("/{tender_id}/pdf")
async def download_pdf(
    tender_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> Response:
    """Stream PDF evaluation report."""
    ctx = await _build_report_context(tender_id, session)
    report_service = ReportService()

    pdf_bytes = await report_service.generate_pdf(
        ctx["tender_data"],
        ctx["bidders"],
        ctx["criteria"],
        ctx["decisions"],
        ctx["fraud_flags"],
        ctx["audit_trail"],
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="report_{tender_id}.pdf"'
        },
    )


@router.get("/{tender_id}/excel")
async def download_excel(
    tender_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> Response:
    """Stream Excel evaluation report."""
    ctx = await _build_report_context(tender_id, session)
    report_service = ReportService()

    excel_bytes = await report_service.generate_excel(
        ctx["tender_data"],
        ctx["bidders"],
        ctx["criteria"],
        ctx["decisions"],
        ctx["fraud_flags"],
        ctx["audit_trail"],
    )

    return Response(
        content=excel_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="report_{tender_id}.xlsx"'
        },
    )


@router.get("/{tender_id}/json")
async def get_json_report(
    tender_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> dict:
    """JSON report for API/GeM integration."""
    ctx = await _build_report_context(tender_id, session)
    report_service = ReportService()

    return await report_service.generate_json(
        ctx["tender_data"],
        ctx["bidders"],
        ctx["criteria"],
        ctx["decisions"],
        ctx["fraud_flags"],
        ctx["audit_trail"],
    )
