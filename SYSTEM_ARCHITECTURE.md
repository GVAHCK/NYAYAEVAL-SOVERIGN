# NyayaEval Sovereign — System Architecture

> Air-Gapped · AI-Powered · Legally Defensible · Fraud Resistant

---

## Overview

NyayaEval Sovereign is an on-premise, air-gapped procurement intelligence platform. It ingests tender documents and bidder submissions, extracts criteria and values using local LLMs + OCR, detects fraud via CV/NLP, evaluates eligibility against GFR 2017 rule engine, routes ambiguous decisions to human reviewers, and produces immutable audit-trail reports — all with zero internet dependency.

**Key metrics:** 5 days → 45 min evaluation · 90–95% extraction accuracy · ₹0 licensing · 100% traceable    

---

## Layer Architecture (11 Layers)

```
┌─────────────────────────────────────────────────────────┐
│  1. INPUT LAYER                                         │
│     Tender PDF  +  Bidder Docs (PDF/XLS/DOC/JPG/PNG)   │
│     Uploaded by: Government Procurement Officer         │
└────────────────────────┬────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────┐
│  2. SECURE INGESTION LAYER                              │
│     • File Validation (format, size, integrity)         │
│     • Virus Scan (ClamAV)                               │
│     • PII Detection & Masking (local NLP)               │
│     • Encryption at rest (AES-256)                      │
│     • Metadata extraction → PostgreSQL                  │
└────────────────────────┬────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────┐
│  3. DOCUMENT PROCESSING LAYER                           │
│     • OCR: Tesseract + DocTR (scanned PDFs/images)      │
│     • Table Extraction: Camelot (financial tables)      │
│     • Layout Parsing: PyMuPDF (structure detection)     │
│     • Image Enhancement: OpenCV (pre-OCR cleanup)       │
│     Output: Structured JSON per document                │
└────────────────────────┬────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────┐
│  4. INTELLIGENCE EXTRACTION (LLM + NLP)                 │
│     • Local LLM: Llama 3 / Mistral 7B (GGUF/AWQ)       │
│     • NER: SpaCy (entities: values, dates, certs)       │
│     • Embeddings: FAISS (semantic similarity)           │
│     • Hybrid: rule regex + LLM for ambiguous fields     │
│     Output: CriteriaSchema + BidderValueMap             │
└────────────────────────┬────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────┐
│  5. FRAUD & ADVERSARIAL DETECTION ENGINE                │
│     Text Fraud:                                         │
│       • Hidden text detection (PDF layer analysis)      │
│       • Font/color anomaly (white-on-white text)        │
│     Image & Visual:                                     │
│       • Seal/Stamp validation (YOLOv8 classifier)       │
│       • Signature presence detection (CNN)              │
│     Cross-Bidder:                                       │
│       • Duplicate certificate detection (hash + embed)  │
│       • Similarity graph (FAISS cosine > 0.95 = flag)   │
│     Output: FraudScore + RiskLevel per bidder           │
└────────────────────────┬────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────┐
│  6. LVAD — LEGALLY VERIFIABLE AI DECISION ENGINE        │
│     Inputs: ExtractedCriteria + Values + FraudScore     │
│     Pipeline per criterion:                             │
│       Criterion → ExtractedValue → RuleEngine(GFR2017)  │
│       → PolicyEngine(MSE/Startup relaxations) → Verdict │
│     Every decision maps to: Policy / Rule / Clause /    │
│     Source evidence (page + bounding box)               │
│     Verdicts: ELIGIBLE | NOT_ELIGIBLE | NEEDS_REVIEW    │
└────────────────────────┬────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────┐
│  7. 3-LAYER CONFIDENCE & ROUTING ENGINE                 │
│     Layer 1 — Document Confidence (OCR quality score)   │
│     Layer 2 — Extraction Confidence (value clarity)     │
│     Layer 3 — Decision Confidence (threshold ambiguity) │
│                                                         │
│     Routing:                                            │
│       All HIGH  → Auto Decision (committed)             │
│       Any MED   → Human Review queue                    │
│       L1 LOW    → Re-scan request                       │
│       All LOW   → Auto-Reject with evidence             │
└────────────────────────┬────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────┐
│  8. HUMAN-IN-THE-LOOP REVIEW DASHBOARD                  │
│     Split-screen: Criteria+Verdict (left) |             │
│                   Source PDF with highlights (right)    │
│     Actions: Approve / Edit+Override / Reject /         │
│              Add Comment                                │
│     All actions → immutable audit log                   │
└────────────────────────┬────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────┐
│  9. AUDIT & GOVERNANCE LAYER                            │
│     • Immutable audit logs (append-only PostgreSQL)     │
│     • Override justification (Who/What/Why)             │
│     • Timestamp + SHA-256 hash (tamper-proof)           │
│     • Role-Based Access Control (RBAC)                  │
│     • Fully traceable & court-defensible output         │
└────────────────────────┬────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────┐
│  10. OUTPUT GENERATION                                  │
│     • Eligibility Matrix (bidder × criterion grid)      │
│     • Detailed Evaluation Report (PDF, signed)          │
│     • Excel Export (XLS)                                │
│     • API Output (JSON — for PFMS/GeM integration)      │
│     • Fraud Alerts Report                               │
└────────────────────────┬────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────┐
│  11. CONTINUOUS LEARNING LOOP                           │
│     Reviewer corrections → Knowledge Base               │
│     (PostgreSQL + VectorDB) → Periodic fine-tuning      │
│     → Rule updates (policy changes) →                   │
│     Confidence calibration                              │
└─────────────────────────────────────────────────────────┘
```

---

## Service Map (Microservices)

| Service | Tech | Responsibility |
|---|---|---|
| `ingestion-svc` | FastAPI + ClamAV | Upload, virus scan, encrypt, store |
| `ocr-svc` | Tesseract + DocTR + OpenCV | OCR, layout parse, table extract |
| `llm-svc` | Llama.cpp + Mistral/Llama3 | Criteria extract, value extract, NER |
| `fraud-svc` | YOLOv8 + FAISS + OpenCV | Seal/sig detect, dup cert, hidden text |
| `rule-engine-svc` | Python + GFR2017 rules | Criterion evaluation, policy apply |
| `confidence-svc` | scikit-learn | 3-layer scoring, routing logic |
| `review-svc` | FastAPI + WebSocket | Human review queue, RBAC |
| `audit-svc` | PostgreSQL append-only | Immutable log, hash chain |
| `report-svc` | WeasyPrint + openpyxl | PDF/Excel generation |
| `learning-svc` | Celery + ChromaDB | Feedback ingestion, fine-tune trigger |
| `api-gateway` | Kong | Auth, rate limit, routing |
| `event-bus` | Kafka | Async inter-service messaging |

---

## Data Flow

```
Upload → MinIO (raw docs)
       → PostgreSQL (metadata, audit)
       → Redis (task queue / cache)
       → FAISS / ChromaDB (embeddings)
       → MinIO (processed output, reports)
```

---

## Database Schema (Core Tables)

```sql
tenders(id, name, upload_ts, encrypted_path, status)
criteria(id, tender_id, text, type, comparator, threshold, mandatory)
bidders(id, tender_id, name, org_type)  -- org_type: MSE|Startup|General
documents(id, bidder_id, file_path, ocr_quality, doc_type)
extractions(id, doc_id, criterion_id, raw_value, normalized_value,
            confidence_l1, confidence_l2, confidence_l3, bbox_ref)
decisions(id, bidder_id, criterion_id, verdict, rule_ref, clause_ref,
          evidence_ref, fraud_score, auto_or_human, ts)
audit_log(id, entity_type, entity_id, actor, action, justification,
          prev_state, new_state, ts, sha256_hash)
```

---

## Deployment

```
Environment:    100% Air-Gapped (no internet required)
Hosting:        On-Premise / Government Data Centre
Models:         GGUF/AWQ quantized (Llama 3 8B / Mistral 7B)
Containers:     Dockerized microservices (Docker Compose → K8s)
GPU:            Optional (CUDA for faster OCR + LLM inference)
Min hardware:   16GB RAM, 8-core CPU, 100GB SSD
```

---

## Security

- AES-256 encryption at rest; TLS 1.3 in transit (internal)
- RBAC: Officer (upload) | Reviewer (review) | Admin (config) | Auditor (read-only)
- PII masking before any LLM processing
- Append-only audit tables (no UPDATE/DELETE on audit_log)
- SHA-256 hash chain on audit records (tamper detection)
- No data ever leaves the air-gapped environment
 