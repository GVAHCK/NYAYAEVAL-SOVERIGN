# NyayaEval Sovereign — Rules & Decision Logic

> GFR 2017 · MSE Policy · Startup Policy · Confidence Cascade

---

## 1. Criterion Types & Comparators

Every criterion extracted from a tender is classified into one of these types:

| Type | Comparator | Example |
|---|---|---|
| `NUMERIC_GTE` | value ≥ threshold | Annual turnover ≥ ₹10 Cr |
| `NUMERIC_LTE` | value ≤ threshold | Bid security ≤ 2% of bid |
| `NUMERIC_RANGE` | low ≤ value ≤ high | Experience 3–10 years |
| `BOOLEAN` | value == true | ISO 9001 certified: yes/no |
| `DATE_AFTER` | date > cutoff | Reg date before 2020-01-01 |
| `DATE_WITHIN` | date within N years | Cert valid within last 3 years |
| `CATEGORICAL` | value in allowed_set | Firm type in {Pvt, Public, LLP} |
| `TEXT_PRESENCE` | keyword/clause present | "Not blacklisted by any Govt body" |
| `SEMANTIC` | embed sim > 0.85 | Qualitative experience descriptions |

---

## 2. GFR 2017 Rule Engine

Rules implemented from General Financial Rules 2017 (Ministry of Finance, India).

### 2.1 Core Eligibility Rules

```python
# Rule GFR-163: Minimum Turnover
def rule_gfr_163(extracted_turnover, threshold):
    """Bidder annual turnover must meet minimum specified."""
    return extracted_turnover >= threshold

# Rule GFR-167: Experience
def rule_gfr_167(years_experience, min_years, similar_work_value):
    """Prior experience in similar works."""
    return years_experience >= min_years and similar_work_value >= 0

# Rule GFR-175: EMD / Bid Security
def rule_gfr_175(emd_submitted, emd_required, bidder_type):
    """EMD waived for MSE (MSME 2006 Act). Others must submit."""
    if bidder_type == "MSE":
        return True  # Exempt per Public Procurement Policy 2012
    return emd_submitted >= emd_required

# Rule GFR-176: Performance Security
def rule_gfr_176(perf_security_pct, bid_value):
    """Performance security = 3% of bid for amounts > ₹25L."""
    return perf_security_pct >= 3.0 if bid_value > 2500000 else True

# Rule GFR-144: Single Bid Rejection
def rule_gfr_144(num_valid_bids):
    """Minimum 3 valid bids required; else re-tender."""
    return num_valid_bids >= 3
```

### 2.2 Document Validity Rules

```python
# Certificate currency check
def rule_cert_validity(cert_date, criterion_window_years=3):
    from datetime import date
    age_years = (date.today() - cert_date).days / 365.25
    return age_years <= criterion_window_years

# Blacklist check
def rule_not_blacklisted(affidavit_text):
    keywords = ["not blacklisted", "not debarred", "not ineligible"]
    return any(k in affidavit_text.lower() for k in keywords)

# GST registration
def rule_gst_valid(gst_number):
    import re
    pattern = r'^\d{2}[A-Z]{5}\d{4}[A-Z]{1}[A-Z\d]{1}[Z]{1}[A-Z\d]{1}$'
    return bool(re.match(pattern, gst_number))
```

---

## 3. Policy Engine — Special Category Relaxations

Applied AFTER base GFR rules. Overrides/relaxes where policy mandates.

### 3.1 MSE Policy (Public Procurement Policy for MSEs, 2012)

```python
MSE_RELAXATIONS = {
    "emd_exempt": True,               # EMD waived
    "turnover_relaxation_pct": 20,    # Turnover threshold reduced by 20%
    "experience_relaxation": True,    # Experience criteria can be relaxed
    "price_preference_pct": 15,       # L1 within 15% → MSE gets preference
    "25pct_procurement_target": True  # Min 25% of total procurement from MSEs
}

def apply_mse_policy(criterion_type, base_threshold, bidder_is_mse):
    if not bidder_is_mse:
        return base_threshold
    if criterion_type == "NUMERIC_GTE" and "turnover" in criterion_type.lower():
        return base_threshold * 0.80  # 20% relaxation
    return base_threshold
```

### 3.2 Startup Policy (DPIIT Startup Recognition)

```python
STARTUP_RELAXATIONS = {
    "prior_experience_exempt": True,   # Experience not required
    "turnover_exempt": True,           # Turnover criteria may be waived
    "emd_exempt": True,                # EMD waived
    "valid_dpiit_cert_required": True  # Must have valid DPIIT certificate
}

def apply_startup_policy(criterion_type, bidder_is_startup, dpiit_valid):
    if bidder_is_startup and dpiit_valid:
        if criterion_type in ("NUMERIC_GTE", "DATE_AFTER"):
            return "EXEMPT"  # Criterion does not apply
    return "APPLY"
```

### 3.3 Women-Led SHG / Cooperative

```python
# Additional 1% price preference + EMD exempt per MoMSME circular
WOMEN_SHG_RELAXATIONS = {
    "emd_exempt": True,
    "additional_price_preference_pct": 1
}
```

---

## 4. 3-Layer Confidence Cascade

### Layer Definitions

```python
from dataclasses import dataclass
from enum import Enum

class ConfidenceLevel(Enum):
    HIGH = "HIGH"    # ≥ 0.85
    MED  = "MED"     # 0.60 – 0.84
    LOW  = "LOW"     # < 0.60

@dataclass
class ConfidenceResult:
    l1_doc: float        # Document/OCR quality score
    l2_extract: float    # Value extraction certainty
    l3_match: float      # Decision match confidence
    
    @property
    def l1(self): return self._band(self.l1_doc)
    @property
    def l2(self): return self._band(self.l2_extract)
    @property
    def l3(self): return self._band(self.l3_match)
    
    def _band(self, score):
        if score >= 0.85: return ConfidenceLevel.HIGH
        if score >= 0.60: return ConfidenceLevel.MED
        return ConfidenceLevel.LOW
```

### Routing Decision Table

| L1 (Doc) | L2 (Extract) | L3 (Match) | Action | Reason |
|---|---|---|---|---|
| HIGH | HIGH | HIGH | **AUTO_COMMIT** | All layers confident |
| HIGH | HIGH | MED | **HUMAN_REVIEW** | Borderline threshold |
| HIGH | MED | any | **HUMAN_REVIEW** | Value ambiguous |
| HIGH | HIGH | LOW | **HUMAN_REVIEW** | Legal ambiguity |
| LOW | any | any | **RESCAN_REQUEST** | Doc unreadable |
| MED | LOW | any | **HUMAN_REVIEW** | Missing data |
| LOW | LOW | LOW | **AUTO_REJECT** | + evidence bundle |

```python
def route_decision(conf: ConfidenceResult, verdict: str) -> str:
    if conf.l1 == ConfidenceLevel.LOW:
        return "RESCAN_REQUEST"
    if (conf.l1 == ConfidenceLevel.HIGH and
        conf.l2 == ConfidenceLevel.HIGH and
        conf.l3 == ConfidenceLevel.HIGH):
        return "AUTO_COMMIT"
    if (conf.l1 == ConfidenceLevel.LOW and
        conf.l2 == ConfidenceLevel.LOW and
        conf.l3 == ConfidenceLevel.LOW):
        return "AUTO_REJECT"
    return "HUMAN_REVIEW"
```

---

## 5. Fraud Detection Rules

### 5.1 Text Fraud

```python
FRAUD_TEXT_RULES = [
    {
        "id": "FRD-T01",
        "name": "hidden_text",
        "desc": "White/invisible text in PDF layers",
        "method": "pdf_layer_analysis",
        "threshold": "any_hidden_chars > 0",
        "severity": "CRITICAL"
    },
    {
        "id": "FRD-T02",
        "name": "font_color_anomaly",
        "desc": "Text color matches background (near-invisible)",
        "method": "color_contrast_check",
        "threshold": "contrast_ratio < 1.5",
        "severity": "HIGH"
    },
    {
        "id": "FRD-T03",
        "name": "numeric_tampering",
        "desc": "Numeric value inconsistent with surrounding context",
        "method": "cross_field_validation",
        "threshold": "deviation > 30% from contextual expectation",
        "severity": "HIGH"
    }
]
```

### 5.2 Image/Visual Fraud

```python
FRAUD_VISUAL_RULES = [
    {
        "id": "FRD-V01",
        "name": "missing_seal",
        "desc": "Required seal/stamp absent on certificate",
        "method": "YOLOv8_seal_detector",
        "threshold": "confidence < 0.70 → flag",
        "severity": "HIGH"
    },
    {
        "id": "FRD-V02",
        "name": "missing_signature",
        "desc": "Signature field blank or not detected",
        "method": "CNN_signature_detector",
        "threshold": "signature_present == False",
        "severity": "HIGH"
    },
    {
        "id": "FRD-V03",
        "name": "image_splicing",
        "desc": "Image metadata inconsistency / copy-paste artifacts",
        "method": "ELA_error_level_analysis",
        "threshold": "ela_anomaly_score > 0.75",
        "severity": "MED"
    }
]
```

### 5.3 Cross-Bidder Fraud

```python
FRAUD_CROSS_RULES = [
    {
        "id": "FRD-X01",
        "name": "duplicate_certificate",
        "desc": "Same certificate (by hash or near-duplicate embed) submitted by 2+ bidders",
        "method": "sha256_hash + faiss_cosine",
        "threshold": "exact_hash_match OR cosine_sim > 0.97",
        "severity": "CRITICAL"
    },
    {
        "id": "FRD-X02",
        "name": "cartel_similarity",
        "desc": "Bid documents suspiciously similar across bidders (same typos, formatting)",
        "method": "faiss_cosine_similarity_graph",
        "threshold": "cosine_sim > 0.95 for 3+ bidders",
        "severity": "HIGH"
    },
    {
        "id": "FRD-X03",
        "name": "director_overlap",
        "desc": "Same director/DIN across multiple bidding entities",
        "method": "NER_entity_matching",
        "threshold": "director_name_match == True",
        "severity": "HIGH"
    }
]

def compute_fraud_score(text_flags, visual_flags, cross_flags) -> float:
    """Weighted fraud risk score 0.0 – 1.0."""
    weights = {"CRITICAL": 0.5, "HIGH": 0.3, "MED": 0.15, "LOW": 0.05}
    score = 0.0
    for flag in text_flags + visual_flags + cross_flags:
        score += weights.get(flag["severity"], 0)
    return min(score, 1.0)
```

### Fraud Risk Levels

| Score | Level | Action |
|---|---|---|
| 0.0 – 0.2 | LOW | Proceed normally |
| 0.2 – 0.5 | MEDIUM | Flag for review, note in report |
| 0.5 – 0.8 | HIGH | Mandatory human review, alert officer |
| 0.8 – 1.0 | CRITICAL | Auto-suspend bid, escalate |

---

## 6. Audit Log Rules

```python
# IMMUTABLE: No UPDATE or DELETE ever on audit_log
# Every state change generates one record

AUDIT_EVENTS = [
    "DOCUMENT_UPLOADED",
    "OCR_COMPLETED",
    "CRITERIA_EXTRACTED",
    "VALUE_EXTRACTED",
    "FRAUD_SCAN_COMPLETED",
    "DECISION_AUTO_COMMITTED",
    "DECISION_QUEUED_REVIEW",
    "HUMAN_APPROVED",
    "HUMAN_OVERRIDDEN",        # must include justification
    "HUMAN_REJECTED",
    "REPORT_GENERATED",
    "REPORT_EXPORTED"
]

def write_audit(session, entity_type, entity_id, actor_id,
                event, prev_state, new_state, justification=""):
    import hashlib, json
    from datetime import datetime
    payload = {
        "ts": datetime.utcnow().isoformat(),
        "entity_type": entity_type,
        "entity_id": str(entity_id),
        "actor": str(actor_id),
        "event": event,
        "prev": prev_state,
        "new": new_state,
        "justification": justification
    }
    payload["sha256"] = hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode()
    ).hexdigest()
    session.execute("INSERT INTO audit_log VALUES (:p)", {"p": payload})
    session.commit()
    # DO NOT session.execute("UPDATE ...") or session.execute("DELETE ...") on audit_log
```

---

## 7. Verdict Schema

Every criterion-bidder pair produces one verdict record:

```json
{
  "verdict_id": "uuid",
  "tender_id": "uuid",
  "bidder_id": "uuid",
  "criterion_id": "uuid",
  "criterion_text": "Annual turnover ≥ ₹10 Crore for last 3 FYs",
  "extracted_value": "₹12.4 Crore (FY 2022-23)",
  "normalized_value": 12400000,
  "threshold": 10000000,
  "comparator": "NUMERIC_GTE",
  "rule_applied": "GFR-163",
  "policy_applied": "MSE_RELAXATION_20PCT",
  "effective_threshold": 8000000,
  "verdict": "ELIGIBLE",
  "confidence": {
    "l1_doc": 0.92,
    "l2_extract": 0.88,
    "l3_match": 0.96,
    "routing": "AUTO_COMMIT"
  },
  "fraud_score": 0.05,
  "fraud_flags": [],
  "evidence": {
    "doc_id": "uuid",
    "page": 3,
    "bbox": [120, 450, 680, 490],
    "ocr_text": "Total Revenue FY 2022-23: Rs. 12,40,00,000"
  },
  "human_review": null,
  "ts": "2025-01-15T10:32:11Z"
}
```

---

## 8. Report Generation Rules

- **Eligibility Matrix**: bidder (rows) × criterion (cols); cell = ELIGIBLE / NOT_ELIGIBLE / REVIEW / EXEMPT
- **Overall verdict**: ELIGIBLE only if ALL mandatory criteria = ELIGIBLE
- **Optional criteria**: flagged but do not block eligibility
- **Fraud alerts**: separate section; CRITICAL flags → orange highlight in matrix
- **Human overrides**: shown with actor name, timestamp, justification
- **Section 65B compliance**: report includes system certificate for e-evidence admissibility

---

## 9. Continuous Learning Rules

```python
LEARNING_TRIGGERS = {
    "human_override_rate": {
        "threshold": 0.15,           # >15% overrides in a week
        "action": "trigger_fine_tune_review"
    },
    "ocr_failure_rate": {
        "threshold": 0.10,           # >10% docs with quality < 0.70
        "action": "retrain_ocr_enhancement_model"
    },
    "confidence_drift": {
        "threshold": 0.05,           # mean conf drops >5% over 30 days
        "action": "recalibrate_confidence_model"
    }
}

# Fine-tuning: only correction pairs used; raw PII docs never leave local DB
# Model updates: staged (shadow mode 1 week) → promoted after validation
```
 