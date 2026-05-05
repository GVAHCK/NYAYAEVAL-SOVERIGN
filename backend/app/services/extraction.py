"""LLM-powered criteria and value extraction with SpaCy NER validation."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, List, Optional
from uuid import UUID

import structlog

from app.models.tender import Criterion, CriterionType
from app.services.ocr import OCRResult

logger = structlog.get_logger(__name__)


@dataclass
class CriterionSchema:
    """Extracted criterion from tender text."""
    text: str
    type: CriterionType
    comparator: Optional[str] = None
    threshold_value: Optional[float] = None
    threshold_unit: Optional[str] = None
    mandatory: bool = True
    source_page: Optional[int] = None
    source_bbox: Optional[dict[str, Any]] = None


@dataclass
class ExtractedValue:
    """Extracted value for a criterion from a bidder document."""
    raw_value: str
    normalized_value: Optional[float] = None
    confidence: float = 0.0
    context_snippet: str = ""
    page_hint: Optional[int] = None
    bbox: Optional[dict[str, Any]] = None


class ExtractionService:
    """LLM criteria/value extraction with NER validation."""

    def __init__(self, llm_client: Any = None) -> None:
        self._llm = llm_client
        self._nlp = None

    def _get_nlp(self) -> Any:
        """Lazy-load SpaCy model."""
        if self._nlp is None:
            try:
                import spacy
                self._nlp = spacy.load("en_core_web_lg")
            except Exception:
                import spacy
                self._nlp = spacy.load("en_core_web_sm")
        return self._nlp

    async def extract_criteria(
        self, tender_text: str
    ) -> List[CriterionSchema]:
        """Extract eligibility criteria from tender OCR text."""
        logger.info("criteria_extraction_started", text_len=len(tender_text))

        if self._llm is None:
            from app.llm.local_llm import get_llm_client
            self._llm = get_llm_client()

        raw_criteria = self._llm.extract_criteria(tender_text)
        criteria: List[CriterionSchema] = []

        for item in raw_criteria:
            try:
                criterion_type = CriterionType(item.get("type", "TEXT_PRESENCE"))
            except ValueError:
                criterion_type = CriterionType.TEXT_PRESENCE

            schema = CriterionSchema(
                text=item.get("text", ""),
                type=criterion_type,
                comparator=item.get("comparator"),
                threshold_value=item.get("threshold_value"),
                threshold_unit=item.get("threshold_unit"),
                mandatory=item.get("mandatory", True),
                source_page=item.get("source_page"),
            )
            criteria.append(schema)

        # Fallback: regex for numeric patterns LLM might have missed
        regex_criteria = self._regex_fallback(tender_text, criteria)
        criteria.extend(regex_criteria)

        logger.info("criteria_extraction_completed", count=len(criteria))
        return criteria

    async def extract_value(
        self,
        criterion: Criterion,
        doc_text: str,
        ocr_quality: float,
    ) -> ExtractedValue:
        """Extract value for a criterion from document text."""
        if self._llm is None:
            from app.llm.local_llm import get_llm_client
            self._llm = get_llm_client()

        # Sliding window: 2000 token chunks, 200 overlap
        chunks = self._create_chunks(doc_text, chunk_size=2000, overlap=200)
        best_extraction: Optional[ExtractedValue] = None
        best_confidence = 0.0

        for chunk in chunks:
            raw_result = self._llm.extract_value(criterion.text, chunk)
            if raw_result is None:
                continue

            raw_value = raw_result.get("raw_value", "")
            confidence = raw_result.get("confidence", 0.0)

            if confidence > best_confidence and raw_value:
                normalized = self._normalize_value(
                    raw_value, criterion.type
                )
                # SpaCy NER validation bonus
                ner_bonus = self._ner_validate(
                    raw_value, criterion.type, chunk
                )
                adjusted_confidence = min(1.0, confidence + ner_bonus)

                best_extraction = ExtractedValue(
                    raw_value=raw_value,
                    normalized_value=normalized,
                    confidence=adjusted_confidence,
                    context_snippet=raw_result.get("context_snippet", chunk[:200]),
                    page_hint=raw_result.get("page_hint"),
                )
                best_confidence = adjusted_confidence

        if best_extraction is None:
            best_extraction = ExtractedValue(
                raw_value="", confidence=0.0, context_snippet=""
            )

        logger.info(
            "value_extracted",
            criterion_type=criterion.type.value,
            confidence=round(best_extraction.confidence, 3),
        )
        return best_extraction

    def _create_chunks(
        self, text: str, chunk_size: int = 2000, overlap: int = 200
    ) -> List[str]:
        """Split text into overlapping chunks by word count."""
        words = text.split()
        chunks: List[str] = []
        start = 0
        while start < len(words):
            end = min(start + chunk_size, len(words))
            chunks.append(" ".join(words[start:end]))
            if end >= len(words):
                break
            start += chunk_size - overlap
        return chunks if chunks else [text]

    def _normalize_value(
        self, raw: str, criterion_type: CriterionType
    ) -> Optional[float]:
        """Normalize raw extracted value to float/bool/date."""
        if criterion_type in {
            CriterionType.NUMERIC_GTE,
            CriterionType.NUMERIC_LTE,
            CriterionType.NUMERIC_RANGE,
        }:
            return self._parse_currency(raw)
        elif criterion_type == CriterionType.BOOLEAN:
            return self._parse_boolean(raw)
        elif criterion_type in {
            CriterionType.DATE_AFTER,
            CriterionType.DATE_WITHIN,
        }:
            parsed_date = self._parse_date(raw)
            if parsed_date:
                return float(parsed_date.timestamp())
            return None
        return None

    def _parse_currency(self, raw: str) -> Optional[float]:
        """Parse Indian currency: ₹, Cr, L, lakhs, crores → float (INR)."""
        cleaned = raw.replace(",", "").replace(" ", "").lower()
        cleaned = cleaned.replace("₹", "").replace("rs.", "").replace("rs", "")
        cleaned = cleaned.replace("inr", "")

        multiplier = 1.0
        if "crore" in cleaned or "cr" in cleaned:
            multiplier = 1e7
            cleaned = re.sub(r"(crores?|cr\.?)", "", cleaned)
        elif "lakh" in cleaned or "lac" in cleaned:
            multiplier = 1e5
            cleaned = re.sub(r"(lakhs?|lacs?|l\.?)", "", cleaned)

        numbers = re.findall(r"[\d.]+", cleaned)
        if numbers:
            try:
                return float(numbers[0]) * multiplier
            except ValueError:
                return None
        return None

    def _parse_boolean(self, raw: str) -> Optional[float]:
        """Parse boolean keywords to float (1.0=True, 0.0=False)."""
        positive = {"yes", "true", "certified", "valid", "present", "available"}
        negative = {"no", "false", "not certified", "invalid", "absent"}
        lower = raw.strip().lower()
        if lower in positive:
            return 1.0
        if lower in negative:
            return 0.0
        return None

    def _parse_date(self, raw: str) -> Optional[datetime]:
        """Parse date string to datetime."""
        from dateutil import parser as date_parser
        try:
            return date_parser.parse(raw, dayfirst=True)
        except (ValueError, TypeError):
            return None

    def _ner_validate(
        self, raw_value: str, criterion_type: CriterionType, context: str
    ) -> float:
        """SpaCy NER validation: bonus if entities confirm extraction."""
        try:
            nlp = self._get_nlp()
            doc = nlp(context[:5000])

            if criterion_type in {
                CriterionType.NUMERIC_GTE,
                CriterionType.NUMERIC_LTE,
            }:
                money_entities = [
                    ent.text for ent in doc.ents if ent.label_ == "MONEY"
                ]
                parsed = self._parse_currency(raw_value)
                for entity in money_entities:
                    entity_val = self._parse_currency(entity)
                    if entity_val and parsed and abs(entity_val - parsed) < parsed * 0.05:
                        return 0.1  # NER confirms value

            elif criterion_type in {
                CriterionType.DATE_AFTER,
                CriterionType.DATE_WITHIN,
            }:
                date_entities = [
                    ent.text for ent in doc.ents if ent.label_ == "DATE"
                ]
                if any(raw_value.lower() in d.lower() for d in date_entities):
                    return 0.1
        except Exception:
            pass
        return 0.0

    def _regex_fallback(
        self,
        text: str,
        existing: List[CriterionSchema],
    ) -> List[CriterionSchema]:
        """Regex fallback for numeric patterns the LLM might have missed."""
        existing_texts = {c.text.lower() for c in existing}
        additional: List[CriterionSchema] = []

        patterns = [
            (r"turnover.*?(?:≥|>=|minimum|min\.?)\s*[₹Rs.]*\s*([\d,.]+)\s*(Cr|Crore|L|Lakh)",
             CriterionType.NUMERIC_GTE, "Annual Turnover"),
            (r"experience.*?(?:≥|>=|minimum|min\.?)\s*(\d+)\s*year",
             CriterionType.NUMERIC_GTE, "Experience Years"),
            (r"EMD.*?(?:≤|<=|maximum|max\.?)\s*[₹Rs.]*\s*([\d,.]+)",
             CriterionType.NUMERIC_LTE, "EMD Amount"),
        ]

        for pattern, ctype, label in patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                if label.lower() not in existing_texts:
                    try:
                        val = float(match.group(1).replace(",", ""))
                    except (ValueError, IndexError):
                        continue
                    additional.append(CriterionSchema(
                        text=match.group(0).strip(),
                        type=ctype,
                        threshold_value=val,
                        mandatory=True,
                    ))
                    existing_texts.add(label.lower())

        return additional
