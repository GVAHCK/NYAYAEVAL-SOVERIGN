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

    return {
        "tender_data": {
            "id": str(tender.id),
            "name": tender.name,
            "reference_number": tender.reference_number,
            "department": tender.department,
            "status": tender.status.value,
        },
        "bidders": [
            {"id": str(b.id), "name": b.name, "org_type": b.org_type.value}
            for b in bidders
        ],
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
        "decisions": [
            {
                "id": str(d.id),
                "bidder_id": str(d.bidder_id),
                "criterion_id": str(d.criterion_id),
                "verdict": d.verdict.value,
                "rule_applied": d.rule_applied,
                "effective_threshold": d.effective_threshold,
                "fraud_score": d.fraud_score,
                "routing": d.routing.value,
            }
            for d in decisions
        ],
        "fraud_flags": [],
        "audit_trail": [],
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
