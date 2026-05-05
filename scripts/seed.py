"""Seed script: create demo tender, bidders, and decisions (NO AUTH)."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))


async def seed() -> None:
    from app.models.db import get_session_factory

    # Run Alembic first
    try:
        from alembic.config import Config
        from alembic import command
        
        cfg = Config("alembic.ini")
        command.upgrade(cfg, "head")
        print("✓ Database migrated")
    except Exception as e:
        print(f"⚠ Migration skipped: {e}")

    factory = get_session_factory()

    async with factory() as session:
        # ── Load Mock Tender ──
        fixtures_dir = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
        tender_path = fixtures_dir / "mock_tender.json"
        bidders_path = fixtures_dir / "mock_bidders.json"

        if tender_path.exists():
            with open(tender_path) as f:
                tender_data = json.load(f)

            from app.models.tender import CriterionType
            from app.repositories.tender_repo import (
                CriterionDTO,
                TenderCreateDTO,
                TenderRepository,
            )

            repo = TenderRepository(session)
            tender = await repo.create(
                TenderCreateDTO(
                    name=tender_data["tender"]["name"],
                    reference_number=tender_data["tender"]["reference_number"],
                    department=tender_data["tender"]["department"],
                    encrypted_path="seed/mock_tender.pdf",
                    officer_id="demo-officer",
                )
            )

            for c in tender_data["criteria"]:
                await repo.add_criterion(
                    tender.id,
                    CriterionDTO(
                        text=c["text"],
                        type=CriterionType(c["type"]),
                        comparator=c.get("comparator"),
                        threshold_value=c.get("threshold_value"),
                        threshold_unit=c.get("threshold_unit"),
                        mandatory=c["mandatory"],
                        source_page=c.get("source_page"),
                    ),
                )

            await session.commit()
            print(f"  ✓ Created tender: {tender_data['tender']['name']} ({len(tender_data['criteria'])} criteria)")

            # ── Load Mock Bidders ──
            if bidders_path.exists():
                with open(bidders_path) as f:
                    bidder_data = json.load(f)

                from app.models.bidder import OrgType
                from app.repositories.bidder_repo import BidderCreateDTO, BidderRepository

                br = BidderRepository(session)
                for b in bidder_data["bidders"]:
                    await br.create(
                        BidderCreateDTO(
                            tender_id=tender.id,
                            name=b["name"],
                            registration_number=b.get("registration_number"),
                            org_type=OrgType(b.get("org_type", "GENERAL")),
                            dpiit_cert_number=b.get("dpiit_cert_number"),
                        )
                    )
                    print(f"  ✓ Created bidder: {b['name']} ({b.get('org_type', 'GENERAL')})")

                await session.commit()

        print("\n" + "=" * 60)
        print("✓ Demo Seed complete!")
        print("=" * 60)
        print("\nAuthentication has been removed for the prototype showcase.")
        print("→ Open http://localhost or http://localhost:5173 to view the dashboard")


if __name__ == "__main__":
    asyncio.run(seed())
