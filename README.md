# 🏛️ NyayaEval Sovereign

<p align="center">
  <strong>An AI-powered, legally-defensible tender evaluation system designed for government procurement.</strong>
</p>

---

## 🧠 Project Context

**NyayaEval Sovereign** is a mission-critical evaluation platform built to automate, audit, and secure the government procurement process. By combining local Large Language Models (LLMs) with robust OCR pipelines, the system processes both structured tender requirements and unstructured bidder submissions (PDFs, scans, images) to produce verifiable, evidence-backed eligibility decisions. 

The system guarantees **compliance with GFR (General Financial Rules)**, executes entirely offline/air-gapped to protect sensitive data, and maintains an immutable cryptographic audit trail of every automated and human action.

### 🎯 Key Outcomes
* **Eligibility Decisions:** Automatically flags bidders as *Eligible*, *Not Eligible*, or *Needs Review*.
* **Evidence Generation:** Provides criterion-level explanations directly citing source document pages and bounding boxes.
* **Fraud Detection:** Generates real-time alerts for document tampering, missing seals, or duplicate/forged submissions.
* **Audit Trail:** Secures every system action with a SHA-256 hash chain for legal defensibility.

---

## ⚙️ Core Features

* **Advanced Document Parsing:** Uses Tesseract and DocTR to extract high-fidelity text from low-quality scans and images.
* **LLM-Based Information Extraction:** Leverages Local LLaMA / Mistral GGUF models for zero-shot extraction of complex requirements without exposing data to external APIs.
* **Rule-Based Decision Engine:** Evaluates extracted data against GFR policies, incorporating dynamic thresholds and boolean logic.
* **Fraud Detection System:** Scans for anomalies, missing official seals, DPIIT certificate inconsistencies, and signs of digital tampering.
* **Reviewer Dashboard:** A human-in-the-loop interface that seamlessly integrates AI decisions with human oversight and overrides.
* **Immutable Audit Logs:** Employs a PostgreSQL append-only ledger secured by database triggers and cryptographic hashing.
* **Air-Gapped Execution:** Zero cloud dependencies. Runs entirely on local sovereign infrastructure.

---

## 🏗️ System Architecture

The platform is designed as a modular, containerized full-stack application.

* **Frontend:** React + Vite + TypeScript (Responsive, premium dark-mode aesthetic)
* **Backend:** FastAPI (Python, High-concurrency async endpoints)
* **Worker Queue:** Celery + Redis (Asynchronous document pipeline)
* **Database:** PostgreSQL (Asyncpg driver + SQLAlchemy ORM)
* **Storage:** MinIO (S3-compatible local object storage)
* **AI Stack:** OCR + NLP + Local LLM + FAISS (Vector retrieval)
* **Infrastructure:** Docker + Docker Compose

### 🔄 Data Flow
`Upload Tender` → `Upload Bidder Docs` → `OCR Processing` → `FAISS Vectorization` → `LLM Extraction` → `Fraud Detection` → `Decision Engine` → `Human Review` → `Immutable Output`

---

## 📁 Project Structure

```text
nyayaeval-sovereign/
├── backend/               # FastAPI application, ORM models, Celery workers
├── frontend/              # React UI, Tailwind styles, state management
├── scripts/               # DB seeding and local testing utilities
├── alembic/               # Database migration scripts
├── docker-compose.yml     # Orchestration for Postgres, Redis, MinIO, ClamAV
├── .env.example           # Example environment configuration
└── run_demo.bat           # One-click startup script for prototype showcase
```

---

## 🔐 Environment Variables

Ensure your `.env` is properly configured before launching. See `.env.example` for defaults.

* `DATABASE_URL`: Asyncpg connection string for PostgreSQL.
* `REDIS_URL`: Connection string for Celery broker and result backend.
* `MINIO_ENDPOINT` / `MINIO_ACCESS_KEY` / `MINIO_SECRET_KEY`: Configuration for the local S3-compatible document storage.
* `LLM_MODEL_PATH`: Absolute path to the locally downloaded GGUF model file (e.g., Mistral-7B).
* `AES_ENCRYPTION_KEY`: A 32-character string used to encrypt sensitive tender documents at rest.

> [!NOTE]
> *For the current Prototype Showcase, the JWT authentication layer has been disabled to allow frictionless demonstration. `JWT_SECRET_KEY` is not required.*

---

## 🚀 Setup & Execution

### 🟢 Prerequisites:
* **Docker** & Docker Compose
* **Python** 3.10+
* **Node.js** 18+

---

### 🟢 Step 1: Clone project
```bash
git clone <repo-url>
cd nyayaeval-sovereign
```

### 🟢 Step 2: Configure environment
```bash
cp .env.example .env
```
*Ensure you set your `AES_ENCRYPTION_KEY` to exactly 32 characters and place your LLM model in the `/models` directory.*

### 🟢 Step 3: Start infrastructure
Start the supporting databases and storage containers:
```bash
docker compose up -d postgres redis minio clamav
```

### 🟢 Step 4: Run migrations & seed data
Initialize the database schemas and load the mock showcase data:
```bash
python scripts/seed.py
```
*This script runs Alembic migrations and automatically populates the system with a mock tender, bidders, and evaluation criteria.*

### 🟢 Step 5: Start backend
Start the FastAPI server and Celery background workers:
```bash
docker compose up -d
```
*(For local development without Docker, use: `uvicorn app.main:app --reload`)*

### 🟢 Step 6: Start frontend
```bash
cd frontend
npm install
npm run dev
```

### 🟢 Step 7: Access application
* **Frontend Dashboard:** [http://localhost:5173](http://localhost:5173)
* **Backend API Docs (Swagger):** [http://localhost:8000/docs](http://localhost:8000/docs)

> [!TIP]
> **Quick Start:** You can also simply run the `run_demo.bat` file in the root directory to execute all the above steps automatically for the prototype showcase!

---

## 📊 Output Description

The system processes the tender and bidder data to generate:
* **Eligibility Matrix:** A clear, color-coded grid mapping every bidder against every criterion.
* **Evidence-Backed Decisions:** Specific citations of *why* a bidder passed or failed.
* **Fraud Alerts:** Actionable badges indicating the severity of detected anomalies.
* **Audit Reports:** Exportable PDF/Excel summaries detailing the complete lifecycle of the evaluation.

---

## 🧪 Demo Flow

1. **Upload Tender:** Define criteria and mandatory requirements.
2. **Upload Bidder Docs:** Submit financial statements, experience certificates, and legal affidavits.
3. **System Evaluates:** The background Celery pipeline OCRs, extracts, and evaluates the documents.
4. **Review Results:** Access the human-in-the-loop dashboard to review edge-cases or AI uncertainties.
5. **Export Report:** Generate the final, tamper-proof decision matrix.

---

## ⚠️ Troubleshooting

* **Backend not running (ECONNREFUSED):** Ensure Docker is running and ports `8000` (FastAPI) and `5432` (Postgres) are not already in use.
* **500 Internal Server Error:** Usually indicates the database was not seeded. Run `python scripts/seed.py`.
* **LLM not loading:** Verify `LLM_MODEL_PATH` in `.env` points to a valid, existing `.gguf` file.
* **Docker issues:** Run `docker compose down -v` to clear volumes, then restart the stack.

---

## 🔥 Future Improvements

* **Multi-language Support:** Expanding NLP extraction to regional Indian languages.
* **Advanced Fraud Analytics:** Image forensics (EXIF manipulation detection) and cross-bidder collusion network graphs.
* **Policy Automation:** Real-time ingestion of updated GFR amendments to dynamically adjust evaluation rules.
