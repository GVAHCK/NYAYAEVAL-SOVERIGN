"""Repository pattern for Tender and Criterion operations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional
from uuid import UUID

import structlog
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.tender import Criterion, CriterionType, Tender, TenderStatus

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class TenderCreateDTO:
    """Data transfer object for creating a tender."""

    name: str
    reference_number: str
    department: str
    encrypted_path: str
    officer_id: str


@dataclass(frozen=True)
class CriterionDTO:
    """Data transfer object for creating/updating a criterion."""

    text: str
    type: CriterionType
    comparator: Optional[str] = None
    threshold_value: Optional[float] = None
    threshold_unit: Optional[str] = None
    mandatory: bool = True
    source_page: Optional[int] = None
    source_bbox: Optional[dict] = None


class TenderRepository:
    """Database operations for Tender entities."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, dto: TenderCreateDTO) -> Tender:
        """Create a new tender record."""
        from datetime import datetime, timezone

        tender = Tender(
            name=dto.name,
            reference_number=dto.reference_number,
            department=dto.department,
            upload_ts=datetime.now(timezone.utc),
            encrypted_path=dto.encrypted_path,
            status=TenderStatus.UPLOADED,
            officer_id=dto.officer_id,
        )
        self._session.add(tender)
        await self._session.flush()
        await self._session.refresh(tender)
        logger.info("tender_created", tender_id=str(tender.id), name=tender.name)
        return tender

    async def get_by_id(self, tender_id: UUID) -> Optional[Tender]:
        """Retrieve a tender by ID with criteria loaded."""
        stmt = (
            select(Tender)
            .where(Tender.id == str(tender_id))
            .options(selectinload(Tender.criteria))
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_officer(
        self,
        officer_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Tender]:
        """List tenders created by an officer, paginated."""
        stmt = (
            select(Tender)
            .where(Tender.officer_id == officer_id)
            .order_by(Tender.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list_all(
        self,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Tender]:
        """List all tenders (no officer filter — demo mode)."""
        stmt = (
            select(Tender)
            .order_by(Tender.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def update_status(
        self, tender_id: UUID, status: TenderStatus
    ) -> Optional[Tender]:
        """Update tender processing status."""
        stmt = (
            update(Tender)
            .where(Tender.id == str(tender_id))
            .values(status=status)
            .returning(Tender)
        )
        result = await self._session.execute(stmt)
        await self._session.flush()
        tender = result.scalar_one_or_none()
        if tender:
            logger.info(
                "tender_status_updated",
                tender_id=str(tender_id),
                new_status=status.value,
            )
        return tender

    async def get_criteria(self, tender_id: UUID) -> List[Criterion]:
        """Get all criteria for a tender."""
        stmt = (
            select(Criterion)
            .where(Criterion.tender_id == str(tender_id))
            .order_by(Criterion.created_at)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def add_criterion(
        self, tender_id: UUID, dto: CriterionDTO
    ) -> Criterion:
        """Add a criterion to a tender."""
        criterion = Criterion(
            tender_id=str(tender_id),
            text=dto.text,
            type=dto.type,
            comparator=dto.comparator,
            threshold_value=dto.threshold_value,
            threshold_unit=dto.threshold_unit,
            mandatory=dto.mandatory,
            source_page=dto.source_page,
            source_bbox=dto.source_bbox,
        )
        self._session.add(criterion)
        await self._session.flush()
        await self._session.refresh(criterion)
        logger.info(
            "criterion_added",
            criterion_id=str(criterion.id),
            tender_id=str(tender_id),
            type=dto.type.value,
        )
        return criterion

    async def bulk_add_criteria(
        self, tender_id: UUID, dtos: List[CriterionDTO]
    ) -> List[Criterion]:
        """Add multiple criteria to a tender."""
        criteria = []
        for dto in dtos:
            criterion = await self.add_criterion(tender_id, dto)
            criteria.append(criterion)
        return criteria

    async def delete_criteria(self, tender_id: UUID) -> int:
        """Delete all criteria for a tender (before re-extraction)."""
        from sqlalchemy import delete as sa_delete

        stmt = sa_delete(Criterion).where(Criterion.tender_id == str(tender_id))
        result = await self._session.execute(stmt)
        await self._session.flush()
        return result.rowcount
