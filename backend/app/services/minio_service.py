"""MinIO service: all object storage operations in one place."""

from __future__ import annotations

import io
import time
from datetime import timedelta
from typing import Literal, Optional

import structlog
from minio import Minio

from app.core.config import get_settings

logger = structlog.get_logger(__name__)


class MinIOService:
    """Centralized MinIO operations with structured logging."""

    def __init__(self, client: Optional[Minio] = None) -> None:
        if client:
            self._client = client
        else:
            settings = get_settings()
            self._client = Minio(
                settings.minio.MINIO_ENDPOINT,
                access_key=settings.minio.MINIO_ACCESS_KEY,
                secret_key=settings.minio.MINIO_SECRET_KEY,
                secure=settings.minio.MINIO_USE_SSL,
            )
        self._settings = get_settings()

    def upload_document(
        self,
        tender_id: str,
        doc_id: str,
        file_bytes: bytes,
        filename: str,
        content_type: str = "application/pdf",
    ) -> str:
        """Upload a document to MinIO. Returns object key."""
        start = time.monotonic()
        object_key = f"{tender_id}/{doc_id}/{filename}"
        bucket = self._settings.minio.MINIO_BUCKET_DOCS

        self._client.put_object(
            bucket,
            object_key,
            io.BytesIO(file_bytes),
            length=len(file_bytes),
            content_type=content_type,
        )

        elapsed_ms = round((time.monotonic() - start) * 1000, 1)
        logger.info(
            "minio_document_uploaded",
            bucket=bucket,
            object_key=object_key,
            size_bytes=len(file_bytes),
            duration_ms=elapsed_ms,
        )
        return object_key

    def download_document(self, object_key: str) -> bytes:
        """Download a document from MinIO."""
        start = time.monotonic()
        bucket = self._settings.minio.MINIO_BUCKET_DOCS

        response = self._client.get_object(bucket, object_key)
        data = response.read()
        response.close()
        response.release_conn()

        elapsed_ms = round((time.monotonic() - start) * 1000, 1)
        logger.info(
            "minio_document_downloaded",
            object_key=object_key,
            size_bytes=len(data),
            duration_ms=elapsed_ms,
        )
        return data

    def get_signed_url(
        self, object_key: str, expires_hours: int = 1
    ) -> str:
        """Generate a presigned GET URL for frontend PDF viewer."""
        bucket = self._settings.minio.MINIO_BUCKET_DOCS
        url = self._client.presigned_get_object(
            bucket,
            object_key,
            expires=timedelta(hours=expires_hours),
        )
        logger.info(
            "minio_signed_url_generated",
            object_key=object_key,
            expires_hours=expires_hours,
        )
        return url

    def upload_report(
        self,
        tender_id: str,
        report_type: Literal["pdf", "xlsx"],
        data: bytes,
    ) -> str:
        """Upload a generated report to MinIO."""
        start = time.monotonic()
        ext = report_type
        content_type = (
            "application/pdf" if report_type == "pdf"
            else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        object_key = f"{tender_id}/report.{ext}"
        bucket = self._settings.minio.MINIO_BUCKET_REPORTS

        self._client.put_object(
            bucket,
            object_key,
            io.BytesIO(data),
            length=len(data),
            content_type=content_type,
        )

        elapsed_ms = round((time.monotonic() - start) * 1000, 1)
        logger.info(
            "minio_report_uploaded",
            bucket=bucket,
            object_key=object_key,
            report_type=report_type,
            size_bytes=len(data),
            duration_ms=elapsed_ms,
        )
        return object_key

    def get_report_url(
        self, tender_id: str, report_type: Literal["pdf", "xlsx"]
    ) -> str:
        """Get presigned URL for a report."""
        ext = report_type
        object_key = f"{tender_id}/report.{ext}"
        bucket = self._settings.minio.MINIO_BUCKET_REPORTS
        return self._client.presigned_get_object(
            bucket,
            object_key,
            expires=timedelta(hours=4),
        )

    def store_ocr_text(self, doc_id: str, text: str) -> str:
        """Store OCR-extracted text to MinIO."""
        start = time.monotonic()
        object_key = f"{doc_id}.txt"
        bucket = self._settings.minio.MINIO_BUCKET_TEXT
        text_bytes = text.encode("utf-8")

        self._client.put_object(
            bucket,
            object_key,
            io.BytesIO(text_bytes),
            length=len(text_bytes),
            content_type="text/plain",
        )

        elapsed_ms = round((time.monotonic() - start) * 1000, 1)
        logger.info(
            "minio_ocr_text_stored",
            object_key=object_key,
            size_bytes=len(text_bytes),
            duration_ms=elapsed_ms,
        )
        return object_key

    def load_ocr_text(self, doc_id: str) -> str:
        """Load OCR text from MinIO."""
        object_key = f"{doc_id}.txt"
        bucket = self._settings.minio.MINIO_BUCKET_TEXT

        response = self._client.get_object(bucket, object_key)
        data = response.read().decode("utf-8")
        response.close()
        response.release_conn()
        return data

    def save_faiss_index(self, index) -> None:
        """Serialize and upload FAISS index to MinIO."""
        import faiss
        import tempfile
        import os

        start = time.monotonic()
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".index")
        faiss.write_index(index, tmp.name)
        tmp.close()

        self._client.fput_object(
            "nyayaeval-system", "faiss.index", tmp.name
        )
        os.unlink(tmp.name)

        elapsed_ms = round((time.monotonic() - start) * 1000, 1)
        logger.info(
            "minio_faiss_saved",
            vectors=index.ntotal,
            duration_ms=elapsed_ms,
        )

    def load_faiss_index(self):
        """Download and deserialize FAISS index from MinIO."""
        import faiss
        import tempfile
        import os

        try:
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".index")
            self._client.fget_object(
                "nyayaeval-system", "faiss.index", tmp.name
            )
            index = faiss.read_index(tmp.name)
            os.unlink(tmp.name)
            return index
        except Exception:
            return None
