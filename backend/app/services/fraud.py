"""Fraud and adversarial detection engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

import structlog

logger = structlog.get_logger(__name__)


class FraudSeverity(str, Enum):
    """Fraud flag severity levels."""
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


SEVERITY_WEIGHTS: Dict[FraudSeverity, float] = {
    FraudSeverity.CRITICAL: 0.5,
    FraudSeverity.HIGH: 0.3,
    FraudSeverity.MEDIUM: 0.15,
    FraudSeverity.LOW: 0.05,
}


@dataclass
class FraudFlag:
    """Individual fraud detection flag."""
    id: str
    rule_id: str
    name: str
    severity: FraudSeverity
    evidence: Dict[str, Any]
    created_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


@dataclass
class FraudScanResult:
    """Aggregated fraud scan result for a document."""
    doc_id: UUID
    flags: List[FraudFlag] = field(default_factory=list)
    score: float = 0.0
    risk_level: str = "LOW"


class FraudDetectionService:
    """Multi-vector fraud detection: text, visual, cross-bidder."""

    async def scan(
        self, doc_path: str, doc_id: UUID, tender_id: UUID
    ) -> FraudScanResult:
        """Run all fraud detection checks on a document."""
        logger.info("fraud_scan_started", doc_id=str(doc_id))

        all_flags: List[FraudFlag] = []

        # Text-based fraud checks
        hidden = await self._detect_hidden_text(doc_path)
        all_flags.extend(hidden)

        font_flags = await self._detect_font_anomaly(doc_path)
        all_flags.extend(font_flags)

        # Visual fraud (seal/signature)
        seal_flags = await self._detect_seal_signature(doc_path)
        all_flags.extend(seal_flags)

        # Compute aggregate score
        score = self.compute_fraud_score(all_flags)
        risk_level = self._risk_level(score)

        result = FraudScanResult(
            doc_id=doc_id,
            flags=all_flags,
            score=score,
            risk_level=risk_level,
        )
        logger.info(
            "fraud_scan_completed",
            doc_id=str(doc_id),
            flags_count=len(all_flags),
            score=round(score, 3),
            risk_level=risk_level,
        )
        return result

    async def scan_cross_bidder(
        self,
        doc_id: UUID,
        tender_id: UUID,
        doc_embedding: Any,
        all_embeddings: Dict[UUID, Any],
    ) -> List[FraudFlag]:
        """Cross-bidder checks: duplicate certs + cartel detection."""
        flags: List[FraudFlag] = []

        dup = await self._detect_duplicate_cert(
            doc_id, doc_embedding, all_embeddings
        )
        flags.extend(dup)

        cartel = await self._detect_cartel(
            tender_id, all_embeddings
        )
        flags.extend(cartel)

        return flags

    async def _detect_hidden_text(self, pdf_path: str) -> List[FraudFlag]:
        """Check for hidden/invisible text in PDF layers."""
        flags: List[FraudFlag] = []
        try:
            import fitz
            doc = fitz.open(pdf_path)
            for page_num in range(len(doc)):
                page = doc[page_num]
                text_dict = page.get_text("dict")
                for block in text_dict.get("blocks", []):
                    if "lines" not in block:
                        continue
                    for line in block["lines"]:
                        for span in line["spans"]:
                            font_size = span.get("size", 12)
                            color = span.get("color", 0)
                            text = span.get("text", "").strip()

                            if not text:
                                continue

                            # Font size < 1 = intentionally hidden
                            if font_size < 1:
                                flags.append(FraudFlag(
                                    id=str(uuid4()),
                                    rule_id="FRD-T01",
                                    name="hidden_text",
                                    severity=FraudSeverity.CRITICAL,
                                    evidence={
                                        "page": page_num + 1,
                                        "text": text[:100],
                                        "font_size": font_size,
                                        "reason": "Font size < 1px",
                                    },
                                ))

                            # White text on white background
                            if color == 16777215:  # 0xFFFFFF = white
                                flags.append(FraudFlag(
                                    id=str(uuid4()),
                                    rule_id="FRD-T01",
                                    name="hidden_text",
                                    severity=FraudSeverity.CRITICAL,
                                    evidence={
                                        "page": page_num + 1,
                                        "text": text[:100],
                                        "color": color,
                                        "reason": "White text (invisible)",
                                    },
                                ))
            doc.close()
        except Exception as exc:
            logger.warning("hidden_text_check_failed", error=str(exc))
        return flags

    async def _detect_font_anomaly(self, pdf_path: str) -> List[FraudFlag]:
        """Check for font/color contrast anomalies."""
        flags: List[FraudFlag] = []
        try:
            import fitz
            doc = fitz.open(pdf_path)
            for page_num in range(len(doc)):
                page = doc[page_num]
                text_dict = page.get_text("dict")
                for block in text_dict.get("blocks", []):
                    if "lines" not in block:
                        continue
                    for line in block["lines"]:
                        for span in line["spans"]:
                            color = span.get("color", 0)
                            text = span.get("text", "").strip()
                            if not text:
                                continue
                            # Extract RGB
                            r = (color >> 16) & 0xFF
                            g = (color >> 8) & 0xFF
                            b = color & 0xFF
                            # Simple luminance
                            lum = 0.299 * r + 0.587 * g + 0.114 * b
                            bg_lum = 255.0  # Assume white background
                            contrast = (max(lum, bg_lum) + 0.05) / (
                                min(lum, bg_lum) + 0.05
                            )
                            if contrast < 1.5 and len(text) > 3:
                                flags.append(FraudFlag(
                                    id=str(uuid4()),
                                    rule_id="FRD-T02",
                                    name="font_color_anomaly",
                                    severity=FraudSeverity.HIGH,
                                    evidence={
                                        "page": page_num + 1,
                                        "text": text[:100],
                                        "contrast_ratio": round(contrast, 2),
                                        "rgb": [r, g, b],
                                    },
                                ))
            doc.close()
        except Exception as exc:
            logger.warning("font_anomaly_check_failed", error=str(exc))
        return flags

    async def _detect_seal_signature(
        self, doc_path: str
    ) -> List[FraudFlag]:
        """YOLOv8 seal/stamp detection on document images."""
        flags: List[FraudFlag] = []
        try:
            from ultralytics import YOLO
            import fitz

            model = YOLO("yolov8n.pt")
            doc = fitz.open(doc_path)

            for page_num in range(len(doc)):
                page = doc[page_num]
                pix = page.get_pixmap(dpi=200)
                img_bytes = pix.tobytes("png")

                import io
                from PIL import Image
                image = Image.open(io.BytesIO(img_bytes))

                results = model(image, verbose=False)
                seal_detected = False

                for result in results:
                    for box in result.boxes:
                        conf = float(box.conf[0])
                        if conf >= 0.70:
                            seal_detected = True

                if not seal_detected:
                    flags.append(FraudFlag(
                        id=str(uuid4()),
                        rule_id="FRD-V01",
                        name="missing_seal",
                        severity=FraudSeverity.HIGH,
                        evidence={
                            "page": page_num + 1,
                            "reason": "No seal/stamp detected with confidence >= 0.70",
                        },
                    ))
            doc.close()
        except Exception as exc:
            logger.warning("seal_detection_failed", error=str(exc))
        return flags

    async def _detect_duplicate_cert(
        self,
        doc_id: UUID,
        doc_embedding: Any,
        all_embeddings: Dict[UUID, Any],
    ) -> List[FraudFlag]:
        """Detect duplicate certificates via FAISS cosine similarity."""
        flags: List[FraudFlag] = []
        try:
            import numpy as np

            if doc_embedding is None:
                return flags

            doc_vec = np.array(doc_embedding).reshape(1, -1)

            for other_id, other_emb in all_embeddings.items():
                if other_id == doc_id:
                    continue
                other_vec = np.array(other_emb).reshape(1, -1)
                # Cosine similarity
                dot = np.dot(doc_vec, other_vec.T)[0][0]
                norm_a = np.linalg.norm(doc_vec)
                norm_b = np.linalg.norm(other_vec)
                if norm_a > 0 and norm_b > 0:
                    sim = dot / (norm_a * norm_b)
                    if sim > 0.97:
                        flags.append(FraudFlag(
                            id=str(uuid4()),
                            rule_id="FRD-X01",
                            name="duplicate_certificate",
                            severity=FraudSeverity.CRITICAL,
                            evidence={
                                "doc_id": str(doc_id),
                                "matching_doc_id": str(other_id),
                                "cosine_similarity": round(float(sim), 4),
                            },
                        ))
        except Exception as exc:
            logger.warning("duplicate_cert_check_failed", error=str(exc))
        return flags

    async def _detect_cartel(
        self,
        tender_id: UUID,
        all_embeddings: Dict[UUID, Any],
    ) -> List[FraudFlag]:
        """Detect cartel behavior via pairwise similarity graph."""
        flags: List[FraudFlag] = []
        try:
            import numpy as np
            from collections import defaultdict

            ids = list(all_embeddings.keys())
            if len(ids) < 3:
                return flags

            # Build similarity adjacency
            similar_pairs: List[tuple[UUID, UUID, float]] = []
            for i in range(len(ids)):
                for j in range(i + 1, len(ids)):
                    vec_a = np.array(all_embeddings[ids[i]]).reshape(1, -1)
                    vec_b = np.array(all_embeddings[ids[j]]).reshape(1, -1)
                    dot = np.dot(vec_a, vec_b.T)[0][0]
                    norm_a = np.linalg.norm(vec_a)
                    norm_b = np.linalg.norm(vec_b)
                    if norm_a > 0 and norm_b > 0:
                        sim = dot / (norm_a * norm_b)
                        if sim > 0.95:
                            similar_pairs.append((ids[i], ids[j], float(sim)))

            # Check if 3+ bidders form a clique
            adj: dict[UUID, set[UUID]] = defaultdict(set)
            for a, b, _ in similar_pairs:
                adj[a].add(b)
                adj[b].add(a)

            for node, neighbors in adj.items():
                if len(neighbors) >= 2:
                    flags.append(FraudFlag(
                        id=str(uuid4()),
                        rule_id="FRD-X02",
                        name="cartel_similarity",
                        severity=FraudSeverity.HIGH,
                        evidence={
                            "tender_id": str(tender_id),
                            "central_doc": str(node),
                            "similar_docs": [str(n) for n in neighbors],
                            "cluster_size": len(neighbors) + 1,
                        },
                    ))
                    break  # One flag per cluster
        except Exception as exc:
            logger.warning("cartel_detection_failed", error=str(exc))
        return flags

    @staticmethod
    def compute_fraud_score(flags: List[FraudFlag]) -> float:
        """Weighted fraud risk score 0.0–1.0."""
        score = sum(SEVERITY_WEIGHTS.get(f.severity, 0.0) for f in flags)
        return min(score, 1.0)

    @staticmethod
    def _risk_level(score: float) -> str:
        """Map score to risk level string."""
        if score >= 0.8:
            return "CRITICAL"
        if score >= 0.5:
            return "HIGH"
        if score >= 0.2:
            return "MEDIUM"
        return "LOW"
