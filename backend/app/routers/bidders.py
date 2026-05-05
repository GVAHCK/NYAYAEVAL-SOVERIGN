"""Fully wired bidder and document upload endpoints — NO AUTH."""

from __future__ import annotations

from typing import List, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db
from app.core.task_runner import dispatch_task
from app.models.bidder import DocType, OrgType
from app.repositories.bidder_repo import BidderCreateDTO, BidderRepository, DocumentCreateDTO
from app.repositories.tender_repo import TenderRepository

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/bidders", tags=["Bidders"])


class BidderCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=500)
    registration_number: Optional[str] = None
    org_type: OrgType = OrgType.GENERAL
    dpiit_cert_number: Optional[str] = None


class BidderResponse(BaseModel):
    id: str
    name: str
    org_type: str
    registration_number: Optional[str] = None
    dpiit_cert_number: Optional[str] = None
    created_at: str
    fraud_score: float = 0.0


class DocumentResponse(BaseModel):
    id: str
    original_filename: str
    doc_type: str
    ocr_quality: Optional[float] = None
    status: str
    created_at: str


class ExtractionResponse(BaseModel):
    id: str
    criterion_id: str
    raw_value: Optional[str] = None
    normalized_value: Optional[float] = None
    confidence_l1: float
    confidence_l2: float
    confidence_l3: float


@router.post("/tenders/{tender_id}/bidders", response_model=BidderResponse, status_code=201)
async def create_bidder(
    tender_id: UUID, body: BidderCreateRequest,
    session: AsyncSession = Depends(get_db),
) -> BidderResponse:
    tr = TenderRepository(session)
    tender = await tr.get_by_id(tender_id)
    if not tender:
        raise HTTPException(404, "Tender not found")

    if body.org_type == OrgType.STARTUP and not body.dpiit_cert_number:
        raise HTTPException(400, "Startup requires dpiit_cert_number")

    repo = BidderRepository(session)
    bidder = await repo.create(BidderCreateDTO(
        tender_id=tender_id, name=body.name,
        registration_number=body.registration_number,
        org_type=body.org_type, dpiit_cert_number=body.dpiit_cert_number,
    ))
    await session.commit()
    return BidderResponse(
        id=str(bidder.id), name=bidder.name, org_type=bidder.org_type.value,
        registration_number=bidder.registration_number,
        dpiit_cert_number=bidder.dpiit_cert_number, created_at=bidder.created_at.isoformat(),
    )


@router.post("/{bidder_id}/documents", response_model=DocumentResponse, status_code=202)
async def upload_document(
    bidder_id: UUID, file: UploadFile = File(...),
    doc_type: DocType = Form(default=DocType.OTHER),
    session: AsyncSession = Depends(get_db),
) -> DocumentResponse:
    from app.services.minio_service import MinIOService
    from app.workers.tasks import process_document, run_fraud_scan

    repo = BidderRepository(session)
    bidder = await repo.get_by_id(bidder_id)
    if not bidder:
        raise HTTPException(404, "Bidder not found")

    # Validate file format via magic bytes
    file_bytes = await file.read()
    if len(file_bytes) < 4:
        raise HTTPException(400, "File too small")
    magic = file_bytes[:4]
    if magic != b"%PDF":
        raise HTTPException(400, "Only PDF files accepted (invalid magic bytes)")

    # Upload to MinIO
    minio_svc = MinIOService()
    obj_key = minio_svc.upload_document(
        str(bidder.tender_id), str(bidder_id), file_bytes,
        file.filename or "document.pdf", "application/pdf",
    )

    doc = await repo.add_document(DocumentCreateDTO(
        bidder_id=bidder_id, file_path=obj_key,
        original_filename=file.filename or "document.pdf", doc_type=doc_type,
    ))
    await session.commit()

    dispatch_task(process_document, str(doc.id))
    dispatch_task(run_fraud_scan, str(doc.id), str(bidder.tender_id))

    return DocumentResponse(
        id=str(doc.id), original_filename=doc.original_filename,
        doc_type=doc.doc_type.value, ocr_quality=doc.ocr_quality,
        status=doc.status.value, created_at=doc.created_at.isoformat(),
    )


@router.get("/{bidder_id}", response_model=BidderResponse)
async def get_bidder(
    bidder_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> BidderResponse:
    repo = BidderRepository(session)
    bidder = await repo.get_by_id(bidder_id)
    if not bidder:
        raise HTTPException(404, "Bidder not found")
    return BidderResponse(
        id=str(bidder.id), name=bidder.name, org_type=bidder.org_type.value,
        registration_number=bidder.registration_number,
        dpiit_cert_number=bidder.dpiit_cert_number, created_at=bidder.created_at.isoformat(),
    )


@router.get("/{bidder_id}/documents", response_model=List[DocumentResponse])
async def list_documents(
    bidder_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> List[DocumentResponse]:
    repo = BidderRepository(session)
    docs = await repo.get_documents(bidder_id)
    return [DocumentResponse(
        id=str(d.id), original_filename=d.original_filename,
        doc_type=d.doc_type.value, ocr_quality=d.ocr_quality,
        status=d.status.value, created_at=d.created_at.isoformat(),
    ) for d in docs]


@router.get("/{bidder_id}/extractions", response_model=List[ExtractionResponse])
async def get_extractions(
    bidder_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> List[ExtractionResponse]:
    repo = BidderRepository(session)
    exts = await repo.get_extractions_by_bidder(bidder_id)
    return [ExtractionResponse(
        id=str(e.id), criterion_id=str(e.criterion_id),
        raw_value=e.raw_value, normalized_value=e.normalized_value,
        confidence_l1=e.confidence_l1, confidence_l2=e.confidence_l2,
        confidence_l3=e.confidence_l3,
    ) for e in exts]


@router.get("/tenders/{tender_id}/bidders", response_model=List[BidderResponse])
async def list_tender_bidders(
    tender_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> List[BidderResponse]:
    repo = BidderRepository(session)
    bidders = await repo.list_by_tender(tender_id)
    return [BidderResponse(
        id=str(b.id), name=b.name, org_type=b.org_type.value,
        registration_number=b.registration_number,
        dpiit_cert_number=b.dpiit_cert_number,
        created_at=b.created_at.isoformat(),
    ) for b in bidders]
