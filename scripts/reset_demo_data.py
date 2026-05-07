"""Reset local data and seed a realistic multi-tender demo dataset."""

from __future__ import annotations

import asyncio
import hashlib
import sys
from pathlib import Path
from uuid import UUID

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(ROOT_DIR / "backend"))


async def reset_and_seed() -> None:
    from sqlalchemy import delete

    from app.models.bidder import Bidder, BidderDocument, DocType, DocumentStatus, Extraction, OrgType
    from app.models.db import Base, get_engine, get_session_factory
    from app.models.decision import AuditLog, Decision, RoutingAction, Verdict
    from app.models.tender import Criterion, CriterionType, Tender, TenderStatus
    from app.repositories.bidder_repo import BidderCreateDTO, BidderRepository, DocumentCreateDTO, ExtractionDTO
    from app.repositories.tender_repo import CriterionDTO, TenderCreateDTO, TenderRepository
    from app.services.minio_service import MinIOService
    from app.services.ocr import OCRService

    docs_dir = Path(__file__).resolve().parent.parent / "crpf_docs"
    tender_pdf = docs_dir / "CRPF_Tender_Document.pdf"
    if not tender_pdf.exists() or not (docs_dir / "Bharat_Armour_Systems_Bid.pdf").exists():
        from generate_pdfs import generate_pdfs

        generate_pdfs()

    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = get_session_factory()
    async with factory() as session:
        for model in [AuditLog, Decision, Extraction, BidderDocument, Bidder, Criterion, Tender]:
            await session.execute(delete(model))
        await session.commit()
        print("Deleted all local tender, bidder, document, extraction, decision, and audit rows.")

        tender_repo = TenderRepository(session)
        bidder_repo = BidderRepository(session)
        minio = MinIOService()
        ocr = OCRService()

        async def create_tender(name: str, ref: str, dept: str, status: TenderStatus) -> Tender:
            tender = await tender_repo.create(
                TenderCreateDTO(
                    name=name,
                    reference_number=ref,
                    department=dept,
                    encrypted_path="demo/seeded-without-upload.pdf",
                    officer_id="demo-procurement-officer",
                )
            )
            await tender_repo.update_status(tender.id, status)
            return tender

        async def add_criteria(tender: Tender, specs: list[tuple[str, CriterionDTO]]) -> dict[str, Criterion]:
            criteria_map: dict[str, Criterion] = {}
            for key, dto in specs:
                criteria_map[key] = await tender_repo.add_criterion(tender.id, dto)
            return criteria_map

        async def add_bidder(
            tender: Tender,
            name: str,
            registration: str,
            org_type: OrgType,
            dpiit: str | None,
            values: dict[str, tuple[str, float, Verdict, RoutingAction, float]],
            criteria_map: dict[str, Criterion],
            doc_path: Path | None = None,
        ) -> Bidder:
            bidder = await bidder_repo.create(
                BidderCreateDTO(
                    tender_id=UUID(str(tender.id)),
                    name=name,
                    registration_number=registration,
                    org_type=org_type,
                    dpiit_cert_number=dpiit,
                )
            )

            doc = None
            ocr_quality = 0.92
            if doc_path is not None and doc_path.exists():
                object_key = minio.upload_document(
                    str(tender.id),
                    str(bidder.id),
                    doc_path.read_bytes(),
                    doc_path.name,
                    "application/pdf",
                )
                doc = await bidder_repo.add_document(
                    DocumentCreateDTO(
                        bidder_id=UUID(str(bidder.id)),
                        file_path=object_key,
                        original_filename=doc_path.name,
                        doc_type=DocType.OTHER,
                    )
                )
                doc_ocr = await ocr.process(str(doc_path), "application/pdf")
                ocr_quality = doc_ocr.quality
                minio.store_ocr_text(str(doc.id), doc_ocr.text)
                await bidder_repo.update_ocr_quality(UUID(str(doc.id)), doc_ocr.quality, f"{doc.id}.txt")
                await bidder_repo.update_document_status(UUID(str(doc.id)), DocumentStatus.PROCESSED)

            for key, criterion in criteria_map.items():
                raw_value, normalized, verdict, routing, fraud_score = values[key]
                if doc is not None:
                    await bidder_repo.create_extraction(
                        ExtractionDTO(
                            doc_id=UUID(str(doc.id)),
                            criterion_id=UUID(str(criterion.id)),
                            raw_value=raw_value,
                            normalized_value=normalized,
                            confidence_l1=ocr_quality,
                            confidence_l2=0.87,
                            confidence_l3=0.91 if verdict == Verdict.ELIGIBLE else 0.64,
                        )
                    )
                await bidder_repo.create_decision(
                    Decision(
                        tender_id=str(tender.id),
                        bidder_id=str(bidder.id),
                        criterion_id=str(criterion.id),
                        verdict=verdict,
                        rule_applied="DEMO-ELIGIBILITY",
                        policy_applied="STARTUP_DPIIT_REVIEW" if org_type == OrgType.STARTUP else None,
                        effective_threshold=criterion.threshold_value,
                        fraud_score=fraud_score,
                        routing=routing,
                    )
                )
            return bidder

        crpf_tender = await create_tender(
            "CRPF Tactical Gear and Body Armor Procurement 2026",
            "CRPF-HQ-2026-05",
            "Central Reserve Police Force - HQ Procurement Cell",
            TenderStatus.COMPLETE,
        )
        tender_bytes = tender_pdf.read_bytes()
        crpf_tender.encrypted_path = minio.upload_document(
            str(crpf_tender.id),
            str(crpf_tender.id),
            tender_bytes,
            tender_pdf.name,
            "application/pdf",
        )
        tender_ocr = await ocr.process(str(tender_pdf), "application/pdf")
        minio.store_ocr_text(str(crpf_tender.id), tender_ocr.text)

        crpf_criteria = await add_criteria(
            crpf_tender,
            [
                ("turnover", CriterionDTO("Average annual turnover of at least 50 Crores over the last 3 years", CriterionType.NUMERIC_GTE, ">=", 500000000, "INR", True)),
                ("dpiit", CriterionDTO("Valid DPIIT certification or applicable registration benefit must be documented", CriterionType.BOOLEAN, "==", 1, "boolean", True)),
                ("iso", CriterionDTO("ISO 9001 certification is mandatory", CriterionType.BOOLEAN, "==", 1, "boolean", True)),
                ("experience", CriterionDTO("At least 3 government or PSU tactical equipment supply references", CriterionType.NUMERIC_GTE, ">=", 3, "clients", True)),
                ("delivery", CriterionDTO("Delivery to all CRPF sector stores within 90 days", CriterionType.NUMERIC_LTE, "<=", 90, "days", True)),
                ("blacklist", CriterionDTO("Blacklisting declaration for the last 5 years is mandatory", CriterionType.BOOLEAN, "==", 1, "boolean", True)),
            ],
        )

        await add_bidder(
            crpf_tender,
            "Tata Advanced Systems Limited",
            "U72900TG2007PLC054125",
            OrgType.GENERAL,
            None,
            {
                "turnover": ("120 Crores", 1200000000, Verdict.ELIGIBLE, RoutingAction.AUTO_COMMIT, 0.08),
                "dpiit": ("No DPIIT certification", 0, Verdict.NOT_ELIGIBLE, RoutingAction.HUMAN_REVIEW, 0.16),
                "iso": ("ISO 9001 Certified", 1, Verdict.ELIGIBLE, RoutingAction.AUTO_COMMIT, 0.06),
                "experience": ("8 government or PSU clients", 8, Verdict.ELIGIBLE, RoutingAction.AUTO_COMMIT, 0.05),
                "delivery": ("75 days", 75, Verdict.ELIGIBLE, RoutingAction.AUTO_COMMIT, 0.04),
                "blacklist": ("No blacklisting in last 5 years", 1, Verdict.ELIGIBLE, RoutingAction.AUTO_COMMIT, 0.03),
            },
            crpf_criteria,
            docs_dir / "Tata_Advanced_Systems_Bid.pdf",
        )
        await add_bidder(
            crpf_tender,
            "Defensys Startups Private Limited",
            "U29308DL2021PTC417892",
            OrgType.STARTUP,
            "DPIIT-7890",
            {
                "turnover": ("15 Crores", 150000000, Verdict.NOT_ELIGIBLE, RoutingAction.HUMAN_REVIEW, 0.12),
                "dpiit": ("DPIIT-7890", 1, Verdict.ELIGIBLE, RoutingAction.AUTO_COMMIT, 0.04),
                "iso": ("ISO 9001 Certified", 1, Verdict.ELIGIBLE, RoutingAction.AUTO_COMMIT, 0.04),
                "experience": ("2 government clients", 2, Verdict.NOT_ELIGIBLE, RoutingAction.HUMAN_REVIEW, 0.18),
                "delivery": ("105 days", 105, Verdict.NOT_ELIGIBLE, RoutingAction.HUMAN_REVIEW, 0.22),
                "blacklist": ("Declaration missing", 0, Verdict.NEEDS_REVIEW, RoutingAction.HUMAN_REVIEW, 0.45),
            },
            crpf_criteria,
            docs_dir / "Defensys_Startups_Bid.pdf",
        )
        await add_bidder(
            crpf_tender,
            "Bharat Armour Systems LLP",
            "AAL-2047",
            OrgType.MSE,
            None,
            {
                "turnover": ("68 Crores", 680000000, Verdict.ELIGIBLE, RoutingAction.AUTO_COMMIT, 0.07),
                "dpiit": ("MSE registration submitted; DPIIT not claimed", 1, Verdict.ELIGIBLE, RoutingAction.HUMAN_REVIEW, 0.14),
                "iso": ("ISO 9001 valid until March 2028", 1, Verdict.ELIGIBLE, RoutingAction.AUTO_COMMIT, 0.05),
                "experience": ("6 government and PSU clients", 6, Verdict.ELIGIBLE, RoutingAction.AUTO_COMMIT, 0.06),
                "delivery": ("88 days", 88, Verdict.ELIGIBLE, RoutingAction.AUTO_COMMIT, 0.07),
                "blacklist": ("No blacklisting in last 5 years", 1, Verdict.ELIGIBLE, RoutingAction.AUTO_COMMIT, 0.03),
            },
            crpf_criteria,
            docs_dir / "Bharat_Armour_Systems_Bid.pdf",
        )

        summary_tenders = [
            (
                "BSF Border Surveillance Drone Procurement 2026",
                "BSF-OPS-UAV-2026-02",
                "Border Security Force - Air Wing Procurement",
                TenderStatus.EVALUATING,
                [("uav", "Minimum 4 hour endurance UAV platform", 4, "hours"), ("service", "Pan-India maintenance support within 72 hours", 72, "hours"), ("security", "Secure encrypted telemetry compliance", 1, "boolean")],
                [("SkyGrid Defence Systems", OrgType.GENERAL, [5, 48, 1]), ("AeroRaksha Innovations", OrgType.STARTUP, [3, 96, 1])],
            ),
            (
                "ITBP High Altitude Winter Clothing Tender 2026",
                "ITBP-QM-WINTER-2026-11",
                "Indo-Tibetan Border Police - Quartermaster Branch",
                TenderStatus.READY,
                [("turnover", "Average annual turnover of at least 20 Crores", 200000000, "INR"), ("samples", "Certified cold chamber test reports down to minus 30 Celsius", 1, "boolean"), ("capacity", "Monthly manufacturing capacity of 25000 sets", 25000, "sets")],
                [("Himalayan Tactical Textiles", OrgType.MSE, [260000000, 1, 30000]), ("NorthShield Garments Pvt Ltd", OrgType.GENERAL, [440000000, 1, 18000])],
            ),
            (
                "CISF Smart Access Control System RFP 2026",
                "CISF-TECH-ACS-2026-07",
                "Central Industrial Security Force - Technology Directorate",
                TenderStatus.COMPLETE,
                [("cyber", "CERT-In empanelled security audit certificate", 1, "boolean"), ("installations", "At least 10 critical infrastructure installations", 10, "sites"), ("sla", "99.5 percent uptime SLA", 99.5, "percent")],
                [("SecureGate Automation Limited", OrgType.GENERAL, [1, 14, 99.7]), ("Sentinel Access Labs", OrgType.STARTUP, [1, 7, 99.2]), ("NexLock Systems India", OrgType.MSE, [1, 11, 99.6])],
            ),
        ]

        for name, ref, dept, status, criterion_specs, bidder_specs in summary_tenders:
            tender = await create_tender(name, ref, dept, status)
            criteria_map = await add_criteria(
                tender,
                [
                    (
                        key,
                        CriterionDTO(
                            text=text,
                            type=CriterionType.NUMERIC_GTE if unit not in {"boolean", "hours"} else (CriterionType.BOOLEAN if unit == "boolean" else CriterionType.NUMERIC_LTE),
                            comparator="==" if unit == "boolean" else ("<=" if unit == "hours" else ">="),
                            threshold_value=value,
                            threshold_unit=unit,
                            mandatory=True,
                        ),
                    )
                    for key, text, value, unit in criterion_specs
                ],
            )
            criterion_keys = [key for key, *_ in criterion_specs]
            for bidder_name, org_type, raw_values in bidder_specs:
                values = {}
                for index, key in enumerate(criterion_keys):
                    criterion = criteria_map[key]
                    raw_value = raw_values[index]
                    passes = raw_value == 1 if criterion.threshold_unit == "boolean" else (
                        raw_value <= criterion.threshold_value if criterion.comparator == "<=" else raw_value >= criterion.threshold_value
                    )
                    values[key] = (
                        str(raw_value),
                        float(raw_value),
                        Verdict.ELIGIBLE if passes else Verdict.NOT_ELIGIBLE,
                        RoutingAction.AUTO_COMMIT if passes else RoutingAction.HUMAN_REVIEW,
                        0.05 if passes else 0.25,
                    )
                await add_bidder(tender, bidder_name, f"DEMO-{ref}-{bidder_name[:4].upper()}", org_type, "DPIIT-DEMO" if org_type == OrgType.STARTUP else None, values, criteria_map)

        session.add(
            AuditLog(
                entity_type="tender",
                entity_id=str(crpf_tender.id),
                actor_id="tec-chairperson",
                event="HUMAN_APPROVED",
                prev_state={"status": "EVALUATING"},
                new_state={"status": "COMPLETE"},
                justification="CRPF demo evaluation reviewed for final showcase report.",
                sha256=hashlib.sha256(str(crpf_tender.id).encode("utf-8")).hexdigest(),
            )
        )
        await session.commit()

    print("Seeded dashboard tenders:")
    print("  CRPF Tactical Gear and Body Armor Procurement 2026 (complete, 3 bidders, full documents)")
    print("  BSF Border Surveillance Drone Procurement 2026 (evaluating)")
    print("  ITBP High Altitude Winter Clothing Tender 2026 (ready)")
    print("  CISF Smart Access Control System RFP 2026 (complete)")
    print("Use crpf_docs/CRPF_Tender_Document.pdf for a fresh upload demo.")
    print("Use the three bidder PDFs in crpf_docs/ for bidder submissions.")


if __name__ == "__main__":
    asyncio.run(reset_and_seed())
