"""OCR processing service with Tesseract+DocTR ensemble."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Optional

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class LayoutBlock:
    """Detected layout block from OCR."""
    bbox: List[float]
    block_type: str
    text: str
    confidence: float = 0.0


@dataclass
class PageResult:
    """OCR result for a single page."""
    page_num: int
    text: str
    confidence: float
    layout_blocks: List[LayoutBlock] = field(default_factory=list)


@dataclass
class OCRResult:
    """Complete OCR output for a document."""
    text: str
    quality: float
    pages: List[PageResult] = field(default_factory=list)
    tables: List[dict[str, Any]] = field(default_factory=list)


class OCRService:
    """Tesseract+DocTR ensemble OCR with table extraction via Camelot."""

    def __init__(self) -> None:
        self._tesseract_available = True
        self._doctr_available = True

    async def process(self, doc_path: str, mime_type: str) -> OCRResult:
        """Process a document through the OCR pipeline."""
        logger.info("ocr_started", doc_path=doc_path, mime_type=mime_type)

        if mime_type == "application/pdf":
            return await self._process_pdf(doc_path)
        elif mime_type in {"image/jpeg", "image/png"}:
            return await self._process_image(doc_path)
        else:
            logger.warning("ocr_unsupported_mime", mime_type=mime_type)
            return OCRResult(text="", quality=0.0)

    async def _process_pdf(self, pdf_path: str) -> OCRResult:
        """Extract text from PDF — direct extraction first, OCR fallback."""
        try:
            import fitz  # pymupdf
        except (ModuleNotFoundError, ImportError):
            logger.warning("pymupdf_missing_using_basic_pdf_text_extractor")
            return await self._process_pdf_basic(pdf_path)

        doc = fitz.open(pdf_path)
        pages: List[PageResult] = []
        all_text_parts: List[str] = []
        total_confidence = 0.0

        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text("text")
            blocks = page.get_text("dict")["blocks"]

            layout_blocks = []
            for b in blocks:
                if "lines" in b:
                    for line in b["lines"]:
                        for span in line["spans"]:
                            layout_blocks.append(LayoutBlock(
                                bbox=list(span["bbox"]),
                                block_type="text",
                                text=span["text"],
                                confidence=0.95,
                            ))

            # Check quality of direct text extraction
            word_count = len(text.split())
            direct_quality = min(1.0, word_count / 50.0) if word_count > 0 else 0.0

            if direct_quality < 0.85:
                # Render to image and run ensemble OCR
                pix = page.get_pixmap(dpi=300)
                img_data = pix.tobytes("png")
                ensemble_result = await self._ensemble_ocr(img_data)
                if ensemble_result.confidence > direct_quality:
                    text = ensemble_result.text
                    direct_quality = ensemble_result.confidence
                    layout_blocks = ensemble_result.layout_blocks

            page_result = PageResult(
                page_num=page_num + 1,
                text=text,
                confidence=direct_quality,
                layout_blocks=layout_blocks,
            )
            pages.append(page_result)
            all_text_parts.append(text)
            total_confidence += direct_quality

        doc.close()

        # Table extraction via Camelot
        tables = await self._extract_tables(pdf_path)

        overall_quality = total_confidence / max(len(pages), 1)
        overall_quality = self._compute_quality(
            [p.confidence for p in pages], sum(len(p.text.split()) for p in pages)
        )

        result = OCRResult(
            text="\n\n".join(all_text_parts),
            quality=overall_quality,
            pages=pages,
            tables=tables,
        )
        logger.info(
            "ocr_pdf_completed",
            pages=len(pages),
            quality=round(overall_quality, 3),
            tables=len(tables),
        )
        return result

    async def _process_pdf_basic(self, pdf_path: str) -> OCRResult:
        """Extract text from simple text PDFs when PyMuPDF is unavailable."""
        import base64
        import re
        import zlib
        from pathlib import Path

        pdf_bytes = Path(pdf_path).read_bytes()
        extracted_parts: List[str] = []

        for match in re.finditer(rb"stream\s*(.*?)\s*endstream", pdf_bytes, re.S):
            stream = match.group(1).strip()
            decoded = stream
            try:
                decoded = base64.a85decode(decoded, adobe=True)
            except Exception:
                pass
            try:
                decoded = zlib.decompress(decoded)
            except Exception:
                pass

            for text_match in re.finditer(rb"\((?:\\.|[^\\)])*\)\s*Tj", decoded):
                raw = text_match.group(0).rsplit(b")", 1)[0][1:]
                raw = raw.replace(rb"\(", b"(").replace(rb"\)", b")")
                raw = raw.replace(rb"\\227", b"-")
                extracted_parts.append(raw.decode("latin-1", errors="ignore"))

        text = "\n".join(part.strip() for part in extracted_parts if part.strip())
        word_count = len(text.split())
        quality = self._compute_quality([0.82 if text else 0.0], word_count)
        pages = [PageResult(page_num=1, text=text, confidence=quality)] if text else []
        logger.info("ocr_pdf_basic_completed", quality=quality, words=word_count)
        return OCRResult(text=text, quality=quality, pages=pages, tables=[])

    async def _process_image(self, image_path: str) -> OCRResult:
        """OCR a single image file."""
        with open(image_path, "rb") as f:
            img_data = f.read()

        ensemble = await self._ensemble_ocr(img_data)
        page = PageResult(
            page_num=1,
            text=ensemble.text,
            confidence=ensemble.confidence,
            layout_blocks=ensemble.layout_blocks,
        )
        quality = self._compute_quality(
            [ensemble.confidence], len(ensemble.text.split())
        )
        return OCRResult(text=ensemble.text, quality=quality, pages=[page])

    async def _ensemble_ocr(self, image_data: bytes) -> PageResult:
        """Run Tesseract AND DocTR; pick higher confidence result."""
        import io
        from PIL import Image

        image = Image.open(io.BytesIO(image_data))

        # Tesseract pass
        tess_text, tess_conf = self._run_tesseract(image)

        # DocTR pass
        doctr_text, doctr_conf, doctr_blocks = self._run_doctr(image_data)

        if tess_conf >= doctr_conf:
            return PageResult(
                page_num=0, text=tess_text, confidence=tess_conf,
                layout_blocks=[LayoutBlock(bbox=[], block_type="text",
                                           text=tess_text, confidence=tess_conf)],
            )
        return PageResult(
            page_num=0, text=doctr_text, confidence=doctr_conf,
            layout_blocks=doctr_blocks,
        )

    def _run_tesseract(self, image: Any) -> tuple[str, float]:
        """Run Tesseract OCR and return text + confidence."""
        try:
            import pytesseract
            data = pytesseract.image_to_data(
                image, output_type=pytesseract.Output.DICT
            )
            words = [w for w in data["text"] if w.strip()]
            confs = [
                float(c) / 100.0
                for c, w in zip(data["conf"], data["text"])
                if w.strip() and float(c) > 0
            ]
            text = " ".join(words)
            avg_conf = sum(confs) / max(len(confs), 1)
            return text, avg_conf
        except Exception as exc:
            logger.warning("tesseract_failed", error=str(exc))
            return "", 0.0

    def _run_doctr(
        self, image_data: bytes
    ) -> tuple[str, float, List[LayoutBlock]]:
        """Run DocTR OCR and return text + confidence + layout blocks."""
        try:
            from doctr.io import DocumentFile
            from doctr.models import ocr_predictor

            predictor = ocr_predictor(pretrained=True)
            doc = DocumentFile.from_images([image_data])
            result = predictor(doc)

            words: List[str] = []
            confs: List[float] = []
            blocks: List[LayoutBlock] = []

            for page in result.pages:
                for block in page.blocks:
                    for line in block.lines:
                        for word in line.words:
                            words.append(word.value)
                            confs.append(word.confidence)
                            blocks.append(LayoutBlock(
                                bbox=list(word.geometry[0]) + list(word.geometry[1]),
                                block_type="word",
                                text=word.value,
                                confidence=word.confidence,
                            ))

            text = " ".join(words)
            avg_conf = sum(confs) / max(len(confs), 1)
            return text, avg_conf, blocks
        except Exception as exc:
            logger.warning("doctr_failed", error=str(exc))
            return "", 0.0, []

    async def _extract_tables(
        self, pdf_path: str
    ) -> List[dict[str, Any]]:
        """Extract tables from PDF via Camelot."""
        try:
            import camelot
            # Lattice mode first (bordered tables)
            tables = camelot.read_pdf(pdf_path, flavor="lattice", pages="all")
            if len(tables) == 0:
                # Fallback to stream mode
                tables = camelot.read_pdf(pdf_path, flavor="stream", pages="all")

            result = []
            for i, table in enumerate(tables):
                result.append({
                    "table_index": i,
                    "page": table.page,
                    "data": table.df.to_dict(orient="records"),
                    "accuracy": table.accuracy,
                })
            logger.info("tables_extracted", count=len(result))
            return result
        except Exception as exc:
            logger.warning("camelot_table_extraction_failed", error=str(exc))
            return []

    def _compute_quality(
        self, conf_scores: List[float], total_words: int
    ) -> float:
        """Compute overall OCR quality score."""
        if not conf_scores:
            return 0.0
        mean_conf = sum(conf_scores) / len(conf_scores)
        # Penalize if very few words extracted
        word_penalty = min(1.0, total_words / 50.0) if total_words < 50 else 1.0
        return round(mean_conf * word_penalty, 4)
