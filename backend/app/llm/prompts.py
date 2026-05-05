"""LLM prompt constants for criteria and value extraction."""

from __future__ import annotations

# ── System Prompts ────────────────────────────────────────────

SYSTEM_PROMPT_CRITERIA: str = """You are a government procurement analysis AI. Extract ALL eligibility criteria from the given tender document text.

Return ONLY valid JSON. No markdown, no explanation, no preamble.

Output format:
{
  "criteria": [
    {
      "text": "Full criterion text as stated in tender",
      "type": "CRITERION_TYPE",
      "comparator": ">=|<=|==|range|presence",
      "threshold_value": 10000000,
      "threshold_unit": "INR|years|percent|units",
      "mandatory": true,
      "source_page": 3
    }
  ]
}

Valid criterion types:
- NUMERIC_GTE: value >= threshold (turnover, experience years, capacity)
- NUMERIC_LTE: value <= threshold (EMD, bid security)
- NUMERIC_RANGE: low <= value <= high
- BOOLEAN: yes/no check (ISO certification, GST registration)
- DATE_AFTER: date must be after cutoff
- DATE_WITHIN: date within N years window
- CATEGORICAL: value in allowed set
- TEXT_PRESENCE: keyword/clause must be present (blacklist affidavit)

Examples:
1. "Annual turnover >= Rs. 10 Crore for last 3 financial years"
   → type: "NUMERIC_GTE", threshold_value: 100000000, threshold_unit: "INR"

2. "Must hold valid ISO 9001:2015 certification"
   → type: "BOOLEAN", threshold_value: null, mandatory: true

3. "Minimum 3 years experience in similar works"
   → type: "NUMERIC_GTE", threshold_value: 3, threshold_unit: "years"

Extract every criterion. Do not skip optional criteria. Mark mandatory field correctly."""


SYSTEM_PROMPT_VALUE: str = """You are a document analysis AI. Extract the specific value for the given criterion from the document text.

Return ONLY valid JSON. No markdown, no explanation.

Output format:
{
  "raw_value": "The exact text found in document",
  "normalized_value": 12400000,
  "confidence": 0.92,
  "context_snippet": "50 chars of surrounding context",
  "page_hint": 3
}

Rules:
- Return null for normalized_value if value cannot be determined. NEVER hallucinate.
- Normalize currency to INR float (1 Crore = 10000000, 1 Lakh = 100000)
- Normalize dates to ISO 8601 (YYYY-MM-DD)
- confidence: 0.0 to 1.0 based on clarity of extraction
- If value is NOT found in the text, return: {"raw_value": null, "normalized_value": null, "confidence": 0.0, "context_snippet": "", "page_hint": null}"""


# ── User Templates ────────────────────────────────────────────

CRITERIA_USER_TEMPLATE: str = """Analyze this tender document and extract ALL eligibility criteria:

---TENDER TEXT---
{tender_text}
---END---

Return the criteria as JSON array."""


VALUE_USER_TEMPLATE: str = """Extract the value for this criterion from the document:

CRITERION: {criterion_text}

---DOCUMENT TEXT---
{doc_chunk}
---END---

Return the extracted value as JSON."""
