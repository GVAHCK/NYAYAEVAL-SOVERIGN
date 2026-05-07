"""Fully wired tender CRUD + evaluation trigger endpoints — NO AUTH."""

from __future__ import annotations

from typing import List, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db
from app.core.task_runner import dispatch_task
from app.models.tender import CriterionType, TenderStatus
from app.repositories.bidder_repo import BidderRepository
from app.repositories.tender_repo import CriterionDTO, TenderCreateDTO, TenderRepository

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/tenders", tags=["Tenders"])


class TenderResponse(BaseModel):
    id: str
    name: str
    reference_number: str
    department: str
    status: str
    created_at: str
    criteria_count: int = 0
    bidder_count: int = 0


class CriterionResponse(BaseModel):
    id: str
    text: str
    type: str
    comparator: Optional[str] = None
    threshold_value: Optional[float] = None
    threshold_unit: Optional[str] = None
    mandatory: bool = True


class TenderDetailResponse(BaseModel):
    tender: TenderResponse
    criteria: List[CriterionResponse]


class CriterionRequest(BaseModel):
    text: str = Field(..., min_length=1)
    type: CriterionType
    comparator: Optional[str] = None
    threshold_value: Optional[float] = None
    threshold_unit: Optional[str] = None
    mandatory: bool = True


class CriteriaBulkRequest(BaseModel):
    criteria: List[CriterionRequest]


def _tender_resp(t, criteria_count: int = 0, bidder_count: int = 0) -> TenderResponse:
    return TenderResponse(
        id=str(t.id), name=t.name, reference_number=t.reference_number,
        department=t.department, status=t.status.value, created_at=t.created_at.isoformat(),
        criteria_count=criteria_count, bidder_count=bidder_count,
    )


@router.post("", response_model=TenderResponse, status_code=201)
async def create_tender(
    file: UploadFile = File(...),
    name: str = Form(...),
    reference_number: str = Form(...),
    department: str = Form(...),
    session: AsyncSession = Depends(get_db),
) -> TenderResponse:
    from app.services.extraction import ExtractionService
    from app.services.minio_service import MinIOService
    from app.services.ocr import OCRService

    import os
    import tempfile
    import traceback
    try:
        file_bytes = await file.read()
        if len(file_bytes) < 4 or file_bytes[:4] != b"%PDF":
            raise HTTPException(status_code=400, detail="Only PDF tender documents are accepted")

        repo = TenderRepository(session)

        tender = await repo.create(TenderCreateDTO(
            name=name, reference_number=reference_number, department=department,
            encrypted_path="pending", officer_id="demo-officer",
        ))
        await repo.update_status(tender.id, TenderStatus.PROCESSING)
        await session.commit()

        # Upload to MinIO
        minio_svc = MinIOService()
        obj_key = minio_svc.upload_document(
            str(tender.id), str(tender.id), file_bytes,
            file.filename or "tender.pdf", file.content_type or "application/pdf",
        )

        tender.encrypted_path = obj_key

        tmp_pdf = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
        try:
            tmp_pdf.write(file_bytes)
            tmp_pdf.close()
            ocr_result = await OCRService().process(tmp_pdf.name, "application/pdf")
        finally:
            try:
                os.unlink(tmp_pdf.name)
            except Exception:
                pass

        minio_svc.store_ocr_text(str(tender.id), ocr_result.text)
        extracted = await ExtractionService().extract_criteria(ocr_result.text)
        criteria_dtos = [
            CriterionDTO(
                text=c.text.strip(),
                type=c.type,
                comparator=c.comparator,
                threshold_value=c.threshold_value,
                threshold_unit=c.threshold_unit,
                mandatory=c.mandatory,
                source_page=c.source_page,
                source_bbox=c.source_bbox,
            )
            for c in extracted
            if c.text and c.text.strip()
        ]
        if criteria_dtos:
            await repo.bulk_add_criteria(tender.id, criteria_dtos)

        await repo.update_status(tender.id, TenderStatus.READY)
        await session.commit()

        # Fetch fresh with criteria
        tender = await repo.get_by_id(tender.id)

        return _tender_resp(tender, criteria_count=len(criteria_dtos))
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise exc
        with open("error_log.txt", "w") as f:
            f.write(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("", response_model=List[TenderResponse])
async def list_tenders(
    limit: int = 50, offset: int = 0, status_filter: Optional[str] = None,
    session: AsyncSession = Depends(get_db),
) -> List[TenderResponse]:
    repo = TenderRepository(session)
    tenders = await repo.list_all(limit, offset)
    result = []
    for t in tenders:
        if status_filter and t.status.value != status_filter:
            continue
        criteria = await repo.get_criteria(t.id)
        br = BidderRepository(session)
        bidders = await br.list_by_tender(t.id)
        result.append(_tender_resp(t, len(criteria), len(bidders)))
    return result


@router.get("/{tender_id}", response_model=TenderDetailResponse)
async def get_tender(
    tender_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> TenderDetailResponse:
    repo = TenderRepository(session)
    tender = await repo.get_by_id(tender_id)
    if tender is None:
        raise HTTPException(status_code=404, detail="Tender not found")
    criteria = await repo.get_criteria(tender_id)
    return TenderDetailResponse(
        tender=_tender_resp(tender, len(criteria)),
        criteria=[CriterionResponse(
            id=str(c.id), text=c.text, type=c.type.value,
            comparator=c.comparator, threshold_value=c.threshold_value,
            threshold_unit=c.threshold_unit, mandatory=c.mandatory,
        ) for c in criteria],
    )


@router.put("/{tender_id}/criteria", response_model=List[CriterionResponse])
async def update_criteria(
    tender_id: UUID, body: CriteriaBulkRequest,
    session: AsyncSession = Depends(get_db),
) -> List[CriterionResponse]:
    repo = TenderRepository(session)
    tender = await repo.get_by_id(tender_id)
    if not tender:
        raise HTTPException(404, "Not found")
    if tender.status in {TenderStatus.EVALUATING, TenderStatus.COMPLETE}:
        raise HTTPException(400, "Cannot modify after evaluation")

    await repo.delete_criteria(tender_id)
    dtos = [CriterionDTO(
        text=c.text, type=c.type, comparator=c.comparator,
        threshold_value=c.threshold_value, threshold_unit=c.threshold_unit,
        mandatory=c.mandatory,
    ) for c in body.criteria]
    criteria = await repo.bulk_add_criteria(tender_id, dtos)

    await repo.update_status(tender_id, TenderStatus.READY)
    await session.commit()

    return [CriterionResponse(
        id=str(c.id), text=c.text, type=c.type.value,
        comparator=c.comparator, threshold_value=c.threshold_value,
        threshold_unit=c.threshold_unit, mandatory=c.mandatory,
    ) for c in criteria]


@router.post("/{tender_id}/evaluate", status_code=202)
async def trigger_evaluation(
    tender_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> dict:
    from app.workers.tasks import run_extraction

    repo = TenderRepository(session)
    tender = await repo.get_by_id(tender_id)
    if not tender:
        raise HTTPException(404, "Not found")
    if tender.status not in {TenderStatus.READY, TenderStatus.EVALUATING}:
        raise HTTPException(400, f"Tender status must be READY or EVALUATING, got {tender.status.value}")

    criteria = await repo.get_criteria(tender_id)
    br = BidderRepository(session)
    bidders = await br.list_by_tender(tender_id)
    existing_decisions = await br.get_decisions(tender_id)

    if not bidders:
        raise HTTPException(400, "No bidders")
    if existing_decisions:
        return {
            "message": "Evaluation already has decisions",
            "tender_id": str(tender_id),
            "task_ids": [],
            "ws_url": f"/ws/tenders/{tender_id}/progress",
        }

    crit_ids = [str(c.id) for c in criteria]
    task_ids = []
    docs_seen = 0
    for bidder in bidders:
        docs = await br.get_documents(bidder.id)
        docs_seen += len(docs)
        processed = [d for d in docs if d.status.value == "PROCESSED"]
        if not processed:
            continue
        for doc in processed:
            task = dispatch_task(run_extraction, str(doc.id), crit_ids, str(tender_id))
            task_ids.append(task.id)

    if not task_ids:
        if docs_seen == 0:
            raise HTTPException(400, "No bidder documents uploaded")
        await repo.update_status(tender_id, TenderStatus.EVALUATING)
        await session.commit()
        raise HTTPException(
            409,
            "Bidder documents are still processing. Wait for OCR to reach PROCESSED, then start evaluation again.",
        )

    await repo.update_status(tender_id, TenderStatus.EVALUATING)
    await session.commit()

    return {
        "message": "Evaluation started", "tender_id": str(tender_id),
        "task_ids": task_ids, "ws_url": f"/ws/tenders/{tender_id}/progress",
    }


@router.get("/{tender_id}/status")
async def get_tender_status(
    tender_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> dict:
    repo = TenderRepository(session)
    tender = await repo.get_by_id(tender_id)
    if not tender:
        raise HTTPException(404, "Not found")
    br = BidderRepository(session)
    decisions = await br.get_decisions(tender_id)
    criteria = await repo.get_criteria(tender_id)
    bidders = await br.list_by_tender(tender_id)
    docs = []
    extraction_count = 0
    for bidder in bidders:
        bidder_docs = await br.get_documents(bidder.id)
        docs.extend(bidder_docs)
        for doc in bidder_docs:
            extraction_count += len(await br.get_extractions_by_doc(doc.id))

    doc_status_counts: dict[str, int] = {}
    for doc in docs:
        doc_status_counts[doc.status.value] = doc_status_counts.get(doc.status.value, 0) + 1

    processed_docs = doc_status_counts.get("PROCESSED", 0)
    total = len(criteria) * len(bidders)
    expected_extractions = len(criteria) * processed_docs
    current_stage = "Tender intake"
    status_message = "Upload tender and bidder documents to begin evaluation."
    if tender.status == TenderStatus.PROCESSING:
        current_stage = "Tender OCR and criteria extraction"
        status_message = "Tender document is being read and eligibility criteria are being extracted."
    elif docs and processed_docs < len(docs):
        current_stage = "Bidder document OCR"
        status_message = "Bidder documents are being scanned/OCR processed before extraction can start."
    elif processed_docs and extraction_count < expected_extractions:
        current_stage = "LLM value extraction"
        status_message = "LLM extraction is mapping bidder document facts to each tender criterion."
    elif extraction_count and len(decisions) < total:
        current_stage = "Rule engine and confidence routing"
        status_message = "Rules, confidence routing, and review decisions are being created."
    elif tender.status == TenderStatus.COMPLETE:
        current_stage = "Review and report ready"
        status_message = "Evaluation decisions are complete and reports can be generated."
    elif tender.status == TenderStatus.READY:
        current_stage = "Ready for evaluation"
        status_message = "Documents are ready. Start evaluation to run extraction and decision routing."

    return {
        "tender_id": str(tender.id), "status": tender.status.value, "name": tender.name,
        "decisions_done": len(decisions), "decisions_total": total,
        "criteria_count": len(criteria), "bidder_count": len(bidders),
        "documents_total": len(docs), "documents_processed": processed_docs,
        "document_status_counts": doc_status_counts,
        "extractions_done": extraction_count,
        "extractions_total": expected_extractions,
        "current_stage": current_stage,
        "status_message": status_message,
        "progress_pct": round((len(decisions) / total) * 100, 1) if total else 0,
        "ws_url": f"/ws/tenders/{tender_id}/progress",
    }


@router.get("/{tender_id}/matrix")
async def get_eligibility_matrix(
    tender_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Return the eligibility matrix for a tender."""
    repo = TenderRepository(session)
    tender = await repo.get_by_id(tender_id)
    if not tender:
        raise HTTPException(404, "Not found")

    criteria = await repo.get_criteria(tender_id)
    br = BidderRepository(session)
    bidders = await br.list_by_tender(tender_id)
    decisions = await br.get_decisions(tender_id)
    docs = []
    extraction_count = 0
    for bidder in bidders:
        bidder_docs = await br.get_documents(bidder.id)
        docs.extend(bidder_docs)
        for doc in bidder_docs:
            extraction_count += len(await br.get_extractions_by_doc(doc.id))
    doc_status_counts: dict[str, int] = {}
    for doc in docs:
        doc_status_counts[doc.status.value] = doc_status_counts.get(doc.status.value, 0) + 1

    return {
        "tender_id": str(tender_id),
        "status": tender.status.value,
        "pipeline": {
            "documents_total": len(docs),
            "documents_processed": doc_status_counts.get("PROCESSED", 0),
            "document_status_counts": doc_status_counts,
            "extractions_done": extraction_count,
            "extractions_total": len(criteria) * doc_status_counts.get("PROCESSED", 0),
            "decisions_done": len(decisions),
            "decisions_total": len(criteria) * len(bidders),
        },
        "bidders": [
            {"id": str(b.id), "name": b.name, "org_type": b.org_type.value}
            for b in bidders
        ],
        "criteria": [
            {
                "id": str(c.id), "text": c.text, "type": c.type.value,
                "mandatory": c.mandatory, "threshold_value": c.threshold_value,
            }
            for c in criteria
        ],
        "decisions": [
            {
                "id": str(d.id), "bidder_id": str(d.bidder_id),
                "criterion_id": str(d.criterion_id), "verdict": d.verdict.value,
                "rule_applied": d.rule_applied, "fraud_score": d.fraud_score,
                "routing": d.routing.value, "reviewed_by": d.reviewed_by,
                "effective_threshold": d.effective_threshold,
                "policy_applied": d.policy_applied,
            }
            for d in decisions
        ],
    }


@router.get("/{tender_id}/fraud-alerts")
async def get_fraud_alerts(
    tender_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Return fraud alerts for a tender (decisions with high fraud_score)."""
    br = BidderRepository(session)
    decisions = await br.get_decisions(tender_id)
    bidders = await br.list_by_tender(tender_id)
    bidder_map = {str(b.id): b.name for b in bidders}

    alerts = []
    for d in decisions:
        if d.fraud_score >= 0.5:
            alerts.append({
                "decision_id": str(d.id),
                "bidder_id": str(d.bidder_id),
                "bidder_name": bidder_map.get(str(d.bidder_id), "Unknown"),
                "criterion_id": str(d.criterion_id),
                "fraud_score": d.fraud_score,
                "verdict": d.verdict.value,
                "routing": d.routing.value,
            })

    return {"tender_id": str(tender_id), "alerts": alerts, "count": len(alerts)}
