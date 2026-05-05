"""Custom exceptions and FastAPI exception handlers (RFC 7807 Problem JSON)."""

from __future__ import annotations

import traceback
from typing import Any, Optional
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

logger = structlog.get_logger(__name__)


class NyayaEvalBaseError(Exception):
    """Base error for all NyayaEval domain exceptions."""

    def __init__(
        self,
        code: str,
        message: str,
        status_http: int = 500,
        detail: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_http = status_http
        self.detail = detail or {}


class MissingConfigError(NyayaEvalBaseError):
    def __init__(self, missing_keys: list[str]) -> None:
        super().__init__(
            code="CONFIG_MISSING",
            message=f"Missing required configuration: {', '.join(missing_keys)}",
            status_http=500,
            detail={"missing_keys": missing_keys},
        )


class VirusDetectedError(NyayaEvalBaseError):
    def __init__(self, filename: str, scanner_output: str = "") -> None:
        super().__init__(
            code="VIRUS_DETECTED",
            message=f"Malware detected in file: {filename}",
            status_http=400,
            detail={"filename": filename, "scanner_output": scanner_output},
        )


class OCRQualityError(NyayaEvalBaseError):
    def __init__(self, doc_id: str, quality: float) -> None:
        super().__init__(
            code="OCR_QUALITY_LOW",
            message=f"OCR quality {quality:.2f} below threshold for doc {doc_id}",
            status_http=422,
            detail={"doc_id": doc_id, "quality": quality},
        )


class LLMParseError(NyayaEvalBaseError):
    def __init__(self, raw_output: str) -> None:
        super().__init__(
            code="LLM_PARSE_ERROR",
            message="Failed to parse LLM output as valid JSON",
            status_http=500,
            detail={"raw_output_preview": raw_output[:200]},
        )


class FraudCriticalError(NyayaEvalBaseError):
    def __init__(self, doc_id: str, flags_count: int) -> None:
        super().__init__(
            code="FRAUD_CRITICAL",
            message=f"Critical fraud detected in document {doc_id}",
            status_http=422,
            detail={"doc_id": doc_id, "flags_count": flags_count},
        )


class ImmutableAuditViolation(NyayaEvalBaseError):
    def __init__(self, message: str = "Audit log integrity violation") -> None:
        super().__init__(
            code="AUDIT_VIOLATION",
            message=message,
            status_http=500,
        )


class UnauthorizedRoleError(NyayaEvalBaseError):
    def __init__(self, role: str, required: list[str]) -> None:
        super().__init__(
            code="UNAUTHORIZED_ROLE",
            message=f"Role {role} not in required roles: {required}",
            status_http=403,
            detail={"current_role": role, "required_roles": required},
        )


class TenderNotFoundError(NyayaEvalBaseError):
    def __init__(self, tender_id: str) -> None:
        super().__init__(
            code="TENDER_NOT_FOUND",
            message=f"Tender {tender_id} not found",
            status_http=404,
            detail={"tender_id": tender_id},
        )


class BidderNotFoundError(NyayaEvalBaseError):
    def __init__(self, bidder_id: str) -> None:
        super().__init__(
            code="BIDDER_NOT_FOUND",
            message=f"Bidder {bidder_id} not found",
            status_http=404,
            detail={"bidder_id": bidder_id},
        )


class DecisionNotFoundError(NyayaEvalBaseError):
    def __init__(self, decision_id: str) -> None:
        super().__init__(
            code="DECISION_NOT_FOUND",
            message=f"Decision {decision_id} not found",
            status_http=404,
            detail={"decision_id": decision_id},
        )


class ReportGenerationError(NyayaEvalBaseError):
    def __init__(self, tender_id: str, reason: str) -> None:
        super().__init__(
            code="REPORT_GENERATION_FAILED",
            message=f"Report generation failed for tender {tender_id}: {reason}",
            status_http=500,
            detail={"tender_id": tender_id, "reason": reason},
        )


def _build_problem_json(
    request: Request,
    exc: NyayaEvalBaseError,
    debug: bool = False,
) -> dict[str, Any]:
    """Build RFC 7807 Problem Detail JSON."""
    request_id = getattr(request.state, "request_id", str(uuid4()))
    body: dict[str, Any] = {
        "type": f"urn:nyayaeval:error:{exc.code.lower()}",
        "title": exc.code,
        "status": exc.status_http,
        "detail": exc.message,
        "instance": request_id,
    }
    if exc.detail:
        body["extensions"] = exc.detail
    if debug:
        body["traceback"] = traceback.format_exc()
    return body


def register_exception_handlers(app: FastAPI) -> None:
    """Register all NyayaEval exception handlers on the FastAPI app."""
    import os

    debug = os.getenv("DEBUG", "false").lower() == "true"

    @app.exception_handler(NyayaEvalBaseError)
    async def nyayaeval_error_handler(
        request: Request, exc: NyayaEvalBaseError
    ) -> JSONResponse:
        logger.error(
            "domain_error",
            code=exc.code,
            message=exc.message,
            status=exc.status_http,
        )
        return JSONResponse(
            status_code=exc.status_http,
            content=_build_problem_json(request, exc, debug),
        )

    @app.exception_handler(ValueError)
    async def value_error_handler(
        request: Request, exc: ValueError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", str(uuid4()))
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "type": "urn:nyayaeval:error:validation",
                "title": "VALIDATION_ERROR",
                "status": 422,
                "detail": str(exc),
                "instance": request_id,
            },
        )

    @app.exception_handler(Exception)
    async def generic_error_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", str(uuid4()))
        logger.exception("unhandled_error", request_id=request_id)
        body: dict[str, Any] = {
            "type": "urn:nyayaeval:error:internal",
            "title": "INTERNAL_ERROR",
            "status": 500,
            "detail": "An unexpected error occurred",
            "instance": request_id,
        }
        if debug:
            body["detail"] = str(exc)
            body["traceback"] = traceback.format_exc()
        return JSONResponse(status_code=500, content=body)
