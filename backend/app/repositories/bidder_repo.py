"""Repository pattern for Bidder, Document, and Decision operations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional
from uuid import UUID

import structlog
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.bidder import (
    Bidder,
    BidderDocument,
    DocType,
    DocumentStatus,
    Extraction,
    OrgType,
)
from app.models.decision import Decision, RoutingAction

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class BidderCreateDTO:
    """Data transfer object for creating a bidder."""

    tender_id: UUID
    name: str
    registration_number: Optional[str] = None
    org_type: OrgType = OrgType.GENERAL
    dpiit_cert_number: Optional[str] = None


@dataclass(frozen=True)
class DocumentCreateDTO:
    """Data transfer object for creating a bidder document."""

    bidder_id: UUID
    file_path: str
    original_filename: str
    doc_type: DocType = DocType.OTHER


@dataclass(frozen=True)
class ExtractionDTO:
    """Data transfer object for creating/updating an extraction."""

    doc_id: UUID
    criterion_id: UUID
    raw_value: Optional[str] = None
    normalized_value: Optional[float] = None
    confidence_l1: float = 0.0
    confidence_l2: float = 0.0
    confidence_l3: float = 0.0
    bbox_page: Optional[int] = None
    bbox_coords: Optional[dict] = None


class BidderRepository:
    """Database operations for Bidder, Document, and Decision entities."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, dto: BidderCreateDTO) -> Bidder:
        """Create a new bidder."""
        bidder = Bidder(
            tender_id=str(dto.tender_id),
            name=dto.name,
            registration_number=dto.registration_number,
            org_type=dto.org_type,
            dpiit_cert_number=dto.dpiit_cert_number,
        )
        self._session.add(bidder)
        await self._session.flush()
        await self._session.refresh(bidder)
        logger.info(
            "bidder_created",
            bidder_id=str(bidder.id),
            tender_id=str(dto.tender_id),
            name=bidder.name,
        )
        return bidder

    async def get_by_id(self, bidder_id: UUID) -> Optional[Bidder]:
        """Get bidder by ID with documents loaded."""
        stmt = (
            select(Bidder)
            .where(Bidder.id == str(bidder_id))
            .options(selectinload(Bidder.documents))
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_tender(self, tender_id: UUID) -> List[Bidder]:
        """List all bidders for a tender."""
        stmt = (
            select(Bidder)
            .where(Bidder.tender_id == str(tender_id))
            .order_by(Bidder.created_at)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_documents(self, bidder_id: UUID) -> List[BidderDocument]:
        """Get all documents for a bidder."""
        stmt = (
            select(BidderDocument)
            .where(BidderDocument.bidder_id == str(bidder_id))
            .order_by(BidderDocument.created_at)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def add_document(self, dto: DocumentCreateDTO) -> BidderDocument:
        """Add a document to a bidder."""
        doc = BidderDocument(
            bidder_id=str(dto.bidder_id),
            file_path=dto.file_path,
            original_filename=dto.original_filename,
            doc_type=dto.doc_type,
            status=DocumentStatus.UPLOADED,
        )
        self._session.add(doc)
        await self._session.flush()
        await self._session.refresh(doc)
        logger.info(
            "document_added",
            doc_id=str(doc.id),
            bidder_id=str(dto.bidder_id),
            filename=dto.original_filename,
        )
        return doc

    async def update_document_status(
        self, doc_id: UUID, status: DocumentStatus
    ) -> Optional[BidderDocument]:
        """Update document processing status."""
        stmt = (
            update(BidderDocument)
            .where(BidderDocument.id == str(doc_id))
            .values(status=status)
            .returning(BidderDocument)
        )
        result = await self._session.execute(stmt)
        await self._session.flush()
        return result.scalar_one_or_none()

    async def update_ocr_quality(
        self, doc_id: UUID, quality: float, text_path: str
    ) -> None:
        """Update OCR quality score and text path after processing."""
        stmt = (
            update(BidderDocument)
            .where(BidderDocument.id == str(doc_id))
            .values(ocr_quality=quality, ocr_text_path=text_path)
        )
        await self._session.execute(stmt)
        await self._session.flush()

    async def create_extraction(self, dto: ExtractionDTO) -> Extraction:
        """Store an extraction result."""
        extraction = Extraction(
            doc_id=str(dto.doc_id),
            criterion_id=str(dto.criterion_id),
            raw_value=dto.raw_value,
            normalized_value=dto.normalized_value,
            confidence_l1=dto.confidence_l1,
            confidence_l2=dto.confidence_l2,
            confidence_l3=dto.confidence_l3,
            bbox_page=dto.bbox_page,
            bbox_coords=dto.bbox_coords,
        )
        self._session.add(extraction)
        await self._session.flush()
        await self._session.refresh(extraction)
        return extraction

    async def get_extractions_by_doc(
        self, doc_id: UUID
    ) -> List[Extraction]:
        """Get all extractions for a document."""
        stmt = (
            select(Extraction)
            .where(Extraction.doc_id == str(doc_id))
            .order_by(Extraction.extracted_at)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_extractions_by_bidder(
        self, bidder_id: UUID
    ) -> List[Extraction]:
        """Get all extractions across all documents for a bidder."""
        stmt = (
            select(Extraction)
            .join(BidderDocument, Extraction.doc_id == BidderDocument.id)
            .where(BidderDocument.bidder_id == str(bidder_id))
            .order_by(Extraction.extracted_at)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def create_decision(self, decision: Decision) -> Decision:
        """Store an evaluation decision."""
        self._session.add(decision)
        await self._session.flush()
        await self._session.refresh(decision)
        return decision

    async def get_decisions(self, tender_id: UUID) -> List[Decision]:
        """Get all decisions for a tender."""
        stmt = (
            select(Decision)
            .where(Decision.tender_id == str(tender_id))
            .order_by(Decision.created_at)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_review_queue(self, tender_id: UUID) -> List[Decision]:
        """Get decisions pending human review, sorted by fraud score."""
        stmt = (
            select(Decision)
            .where(
                Decision.tender_id == str(tender_id),
                Decision.routing == RoutingAction.HUMAN_REVIEW,
                Decision.reviewed_by.is_(None),
            )
            .order_by(Decision.fraud_score.desc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_decision_by_id(
        self, decision_id: UUID
    ) -> Optional[Decision]:
        """Get a single decision by ID."""
        stmt = select(Decision).where(Decision.id == str(decision_id))
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_all_review_queue(self) -> List[Decision]:
        """Get all decisions pending human review across all tenders."""
        stmt = (
            select(Decision)
            .where(
                Decision.routing == RoutingAction.HUMAN_REVIEW,
                Decision.reviewed_by.is_(None),
            )
            .order_by(Decision.fraud_score.desc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

