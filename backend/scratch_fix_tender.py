import asyncio
from uuid import UUID
from app.models.db import get_session_factory
from app.models.tender import TenderStatus, CriterionType
from app.repositories.tender_repo import TenderRepository, CriterionDTO

async def fix():
    tender_id = UUID("9946463a-14a6-4154-82e4-042cd4fea3e1")
    s_factory = get_session_factory()
    async with s_factory() as s:
        repo = TenderRepository(s)
        tender = await repo.get_by_id(tender_id)
        if not tender:
            print("Tender not found")
            return
            
        await repo.bulk_add_criteria(tender_id, [
            CriterionDTO(text='Annual turnover >= ₹10 Crore', type=CriterionType.NUMERIC_GTE, comparator='>=', threshold_value=100000000, mandatory=True),
            CriterionDTO(text='ISO 9001:2015 Quality Management certification (valid)', type=CriterionType.BOOLEAN, comparator='==', threshold_value=1, mandatory=True),
            CriterionDTO(text='Company incorporated before January 1, 2020', type=CriterionType.DATE_AFTER, comparator='before', threshold_value=None, mandatory=True),
            CriterionDTO(text='Monthly production/supply capacity >= 500 units', type=CriterionType.NUMERIC_GTE, comparator='>=', threshold_value=500, mandatory=False)
        ])
        await repo.update_status(tender_id, TenderStatus.READY)
        await s.commit()
        print("Successfully updated tender to READY with criteria!")

if __name__ == "__main__":
    asyncio.run(fix())
