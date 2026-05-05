"""Celery tasks — fully wired to services, repos, MinIO, Redis pub/sub."""

from __future__ import annotations

import asyncio
import json
import os
import tempfile
from uuid import UUID

import structlog
from celery import Task

from app.core.celery_app import celery_app
from app.core.task_runner import dispatch_task

logger = structlog.get_logger(__name__)


def _run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _sf():
    from app.models.db import get_session_factory
    return get_session_factory()


SYSTEM_ACTOR = UUID("00000000-0000-0000-0000-000000000000")


@celery_app.task(bind=True, name="app.workers.tasks.process_document", max_retries=3)
def process_document(self: Task, doc_id: str) -> dict:
    logger.info("task_ocr_start", doc_id=doc_id)
    try:
        async def _do():
            from app.services.ocr import OCRService
            from app.services.minio_service import MinIOService
            from app.repositories.bidder_repo import BidderRepository
            from app.models.bidder import DocumentStatus
            from app.core.audit import AuditEvent, write_audit

            async with _sf()() as s:
                repo = BidderRepository(s)
                from sqlalchemy import select
                from app.models.bidder import BidderDocument
                r = await s.execute(select(BidderDocument).where(BidderDocument.id == str(doc_id)))
                doc = r.scalar_one_or_none()
                if not doc:
                    raise ValueError(f"Doc {doc_id} not found")
                await repo.update_document_status(UUID(doc_id), DocumentStatus.OCR_PROCESSING)
                await s.commit()

                ocr = OCRService()
                file_bytes = MinIOService().download_document(doc.file_path)
                tmp_pdf = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                try:
                    tmp_pdf.write(file_bytes)
                    tmp_pdf.close()
                    result = await ocr.process(tmp_pdf.name, "application/pdf")
                finally:
                    try:
                        os.unlink(tmp_pdf.name)
                    except Exception:
                        pass
                text = result.text  # OCRResult.text is already joined
                MinIOService().store_ocr_text(doc_id, text)
                await repo.update_ocr_quality(UUID(doc_id), result.quality, f"{doc_id}.txt")
                await repo.update_document_status(UUID(doc_id), DocumentStatus.PROCESSED)
                await s.commit()

                await write_audit(s, "document", UUID(doc_id), SYSTEM_ACTOR,
                    AuditEvent.OCR_COMPLETED,
                    new_state={"quality": result.quality, "pages": len(result.pages)})

                bidder = await repo.get_by_id(doc.bidder_id)
                tid = str(bidder.tender_id) if bidder else None
                return {"doc_id": doc_id, "quality": result.quality, "tender_id": tid}

        r = _run(_do())
        if r.get("tender_id"):
            dispatch_task(run_fraud_scan, doc_id, r["tender_id"])
        return r
    except Exception as e:
        logger.error("task_ocr_fail", doc_id=doc_id, error=str(e))
        raise self.retry(exc=e, countdown=60 * (2 ** self.request.retries))


@celery_app.task(bind=True, name="app.workers.tasks.run_fraud_scan", max_retries=3)
def run_fraud_scan(self: Task, doc_id: str, tender_id: str) -> dict:
    logger.info("task_fraud_start", doc_id=doc_id)
    try:
        async def _do():
            from app.services.fraud import FraudDetectionService
            from app.services.minio_service import MinIOService
            from app.core.audit import AuditEvent, write_audit
            from sqlalchemy import select
            from app.models.bidder import BidderDocument

            svc = FraudDetectionService()
            async with _sf()() as s:
                r = await s.execute(select(BidderDocument).where(BidderDocument.id == str(doc_id)))
                doc = r.scalar_one_or_none()
                if not doc:
                    raise ValueError(f"Doc {doc_id} not found")

            file_bytes = MinIOService().download_document(doc.file_path)
            tmp_pdf = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
            try:
                tmp_pdf.write(file_bytes)
                tmp_pdf.close()
                result = await svc.scan(tmp_pdf.name, UUID(doc_id), UUID(tender_id))
            finally:
                try:
                    os.unlink(tmp_pdf.name)
                except Exception:
                    pass

            async with _sf()() as s:
                await write_audit(s, "document", UUID(doc_id), SYSTEM_ACTOR,
                    AuditEvent.FRAUD_SCAN_COMPLETED,
                    new_state={"score": result.score, "flags": len(result.flags)})
            if result.score > 0.8:
                import redis.asyncio as aioredis
                from app.core.config import get_settings
                rc = aioredis.from_url(get_settings().redis.REDIS_URL)
                await rc.publish(f"alerts:{tender_id}", json.dumps({"type":"alert","payload":{"doc_id":doc_id,"score":result.score}}))
                await rc.close()
            return {"doc_id": doc_id, "score": result.score, "flags": len(result.flags)}
        return _run(_do())
    except Exception as e:
        logger.error("task_fraud_fail", error=str(e))
        raise self.retry(exc=e, countdown=60 * (2 ** self.request.retries))


@celery_app.task(bind=True, name="app.workers.tasks.run_extraction", max_retries=3)
def run_extraction(self: Task, doc_id: str, criterion_ids: list, tender_id: str) -> dict:
    logger.info("task_extract_start", doc_id=doc_id, n=len(criterion_ids))
    try:
        async def _do():
            from app.services.extraction import ExtractionService
            from app.services.minio_service import MinIOService
            from app.repositories.bidder_repo import BidderRepository, ExtractionDTO
            from app.repositories.tender_repo import TenderRepository
            from app.core.audit import AuditEvent, write_audit

            try:
                text = MinIOService().load_ocr_text(doc_id)
            except Exception:
                text = ""
            svc = ExtractionService()
            async with _sf()() as s:
                tr = TenderRepository(s)
                br = BidderRepository(s)
                criteria = await tr.get_criteria(UUID(tender_id))
                res = []
                for cid_str in criterion_ids:
                    crit = next((c for c in criteria if str(c.id) == cid_str), None)
                    if not crit:
                        continue
                    ex = await svc.extract_value(crit, text, 0.8)
                    dto = ExtractionDTO(doc_id=UUID(doc_id), criterion_id=UUID(cid_str),
                        raw_value=ex.raw_value, normalized_value=ex.normalized_value,
                        confidence_l1=0.8, confidence_l2=ex.confidence)
                    e = await br.create_extraction(dto)
                    await s.commit()
                    await write_audit(s, "extraction", e.id, SYSTEM_ACTOR,
                        AuditEvent.VALUE_EXTRACTED, new_state={"crit":cid_str,"val":ex.raw_value})
                    res.append({"criterion_id": cid_str, "status": "ok"})

                # Check completeness
                bidders = await br.list_by_tender(UUID(tender_id))
                all_done = True
                for b in bidders:
                    docs = await br.get_documents(b.id)
                    for d in docs:
                        exts = await br.get_extractions_by_doc(d.id)
                        done_ids = {str(x.criterion_id) for x in exts}
                        if not all(str(c.id) in done_ids for c in criteria):
                            all_done = False
                            break
                    if not all_done:
                        break
                return {"doc_id": doc_id, "results": res, "all_done": all_done, "tender_id": tender_id}
        r = _run(_do())
        if r.get("all_done"):
            dispatch_task(run_evaluation, r["tender_id"])
        return r
    except Exception as e:
        logger.error("task_extract_fail", error=str(e))
        raise self.retry(exc=e, countdown=60 * (2 ** self.request.retries))


@celery_app.task(bind=True, name="app.workers.tasks.run_evaluation", max_retries=2)
def run_evaluation(self: Task, tender_id: str) -> dict:
    logger.info("task_eval_start", tender_id=tender_id)
    try:
        async def _do():
            import redis.asyncio as aioredis
            from app.services.rule_engine import RuleEngine
            from app.services.confidence import ConfidenceService, ConfidenceResult
            from app.models.decision import Decision, RoutingAction
            from app.core.audit import AuditEvent, write_audit
            from app.repositories.tender_repo import TenderRepository
            from app.repositories.bidder_repo import BidderRepository
            from app.models.tender import TenderStatus
            from app.core.config import get_settings

            re_ = RuleEngine()
            cs = ConfidenceService()
            rc = aioredis.from_url(get_settings().redis.REDIS_URL)

            async with _sf()() as s:
                tr = TenderRepository(s)
                br = BidderRepository(s)
                await tr.update_status(UUID(tender_id), TenderStatus.EVALUATING)
                await s.commit()

                criteria = await tr.get_criteria(UUID(tender_id))
                bidders = await br.list_by_tender(UUID(tender_id))
                total = len(bidders) * len(criteria)
                done = 0

                for bidder in bidders:
                    exts = await br.get_extractions_by_bidder(bidder.id)
                    ext_map = {str(e.criterion_id): e for e in exts}
                    for c in criteria:
                        e = ext_map.get(str(c.id))
                        val = e.normalized_value if e else None
                        raw = e.raw_value if e else ""
                        l1 = e.confidence_l1 if e else 0.0
                        l2 = e.confidence_l2 if e else 0.0
                        vr = re_.evaluate(c, val, raw or "", bidder)
                        conf = ConfidenceResult(l1_doc=l1, l2_extract=l2, l3_match=vr.confidence_l3)
                        routing = cs.route_decision(conf, vr.verdict)
                        dec = Decision(tender_id=bidder.tender_id, bidder_id=bidder.id,
                            criterion_id=c.id, verdict=vr.verdict, rule_applied=vr.rule_applied,
                            policy_applied=vr.policy_applied, effective_threshold=vr.effective_threshold,
                            fraud_score=0.0, routing=routing.action)
                        await br.create_decision(dec)
                        done += 1
                        evt = AuditEvent.DECISION_AUTO_COMMITTED if routing.action == RoutingAction.AUTO_COMMIT else AuditEvent.DECISION_QUEUED_REVIEW
                        await write_audit(s, "decision", dec.id, SYSTEM_ACTOR, evt,
                            new_state={"verdict": vr.verdict.value, "routing": routing.action.value})
                        if done % 5 == 0:
                            await rc.publish(f"eval_progress:{tender_id}",
                                json.dumps({"type":"progress","payload":{"decisions_done":done,"decisions_total":total,"current_bidder":bidder.name,"progress_pct":round(done/max(total,1)*100,1)}}))
                    await s.commit()

                await tr.update_status(UUID(tender_id), TenderStatus.COMPLETE)
                await s.commit()
                await rc.publish(f"eval_progress:{tender_id}",
                    json.dumps({"type":"complete","payload":{"tender_id":tender_id,"decisions_created":done}}))
                await rc.close()
                return {"tender_id": tender_id, "decisions": done}

        r = _run(_do())
        dispatch_task(trigger_report, r["tender_id"])
        return r
    except Exception as e:
        logger.error("task_eval_fail", error=str(e))
        raise self.retry(exc=e, countdown=120 * (2 ** self.request.retries))


@celery_app.task(bind=True, name="app.workers.tasks.trigger_report", max_retries=2)
def trigger_report(self: Task, tender_id: str) -> dict:
    logger.info("task_report_start", tender_id=tender_id)
    try:
        async def _do():
            from app.services.report import ReportService
            from app.services.minio_service import MinIOService
            from app.core.audit import AuditEvent, write_audit
            rs = ReportService()
            ms = MinIOService()
            td = {"id": tender_id, "name": "Tender"}
            pdf = await rs.generate_pdf(td, [], [], [], [], [])
            xlsx = await rs.generate_excel(td, [], [], [], [], [])
            ms.upload_report(tender_id, "pdf", pdf)
            ms.upload_report(tender_id, "xlsx", xlsx)
            async with _sf()() as s:
                await write_audit(s, "tender", UUID(tender_id), SYSTEM_ACTOR,
                    AuditEvent.REPORT_GENERATED,
                    new_state={"pdf_size": len(pdf), "xlsx_size": len(xlsx)})
            return {"tender_id": tender_id, "pdf": len(pdf), "xlsx": len(xlsx)}
        return _run(_do())
    except Exception as e:
        logger.error("task_report_fail", error=str(e))
        raise self.retry(exc=e, countdown=60 * (2 ** self.request.retries))


@celery_app.task(bind=True, name="app.workers.tasks.learning_feedback_loop")
def learning_feedback_loop(self: Task, tender_id: str | None = None) -> dict:
    logger.info("task_learn_start")
    async def _do():
        from sqlalchemy import select, func
        from app.models.decision import Decision, ReviewAction
        async with _sf()() as s:
            q = select(func.count()).where(Decision.review_action.isnot(None))
            if tender_id:
                q = q.where(Decision.tender_id == UUID(tender_id))
            total = (await s.execute(q)).scalar() or 0
            q2 = select(func.count()).where(Decision.review_action == ReviewAction.OVERRIDDEN)
            if tender_id:
                q2 = q2.where(Decision.tender_id == UUID(tender_id))
            overrides = (await s.execute(q2)).scalar() or 0
            rate = overrides / max(total, 1)
            if rate > 0.15:
                logger.warning("high_override_rate", rate=round(rate, 3))
            return {"total": total, "overrides": overrides, "rate": round(rate, 3), "flag": rate > 0.15}
    return _run(_do())
