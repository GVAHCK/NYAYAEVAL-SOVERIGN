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
* `LLM_FALLBACK_API_KEY`: Optional API key used only when local GGUF model is unavailable.
* `LLM_FALLBACK_MODEL`: Optional fallback model name (default: `gpt-4o-mini`).
* `CELERY_TASK_ALWAYS_EAGER`: Set `true` to run Celery tasks inline when Redis/broker is unavailable.
* `LOCAL_STORAGE_DIR`: Local filesystem directory used when MinIO is unavailable.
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

### 🟡 Local Windows Setup (No Docker)
If you prefer not to use Docker, you can run all services directly on Windows natively.

#### 1) Initial Python Backend Setup
First, install the required dependencies and run the local setup batch script. Open a PowerShell terminal and run:

```powershell
cd nyayaeval-sovereign\backend

# Install the lightweight local dependencies
pip install -r requirements-local.txt

# Run the local setup script to fix any dependency conflicts (e.g., python-jose vs jose)
.\setup_local.bat
```

#### 2) Start Redis Natively (Terminal 1)
Redis powers the Celery task queue for background processing. Since Redis isn't natively supported on Windows out of the box, use the popular community port:

1. Download `Redis-x64-5.0.14.1.zip` from: [tporadowski/redis releases](https://github.com/tporadowski/redis/releases)
2. Extract the folder (e.g., to `D:\Downloads\Redis-x64-5.0.14.1`)
3. Open a PowerShell terminal, navigate to the folder, and start it:
   ```powershell
   cd D:\Downloads\Redis-x64-5.0.14.1
   .\redis-server.exe
   ```
   *(Keep this terminal open)*

#### 3) Start MinIO Natively (Terminal 2)
MinIO stores the uploaded tender documents.

1. Open a new PowerShell terminal and create a folder for it:
   ```powershell
   mkdir D:\minio
   cd D:\minio
   ```
2. Download the MinIO Windows executable:
   ```powershell
   Invoke-WebRequest -Uri "https://dl.min.io/server/minio/release/windows-amd64/minio.exe" -OutFile "minio.exe"
   ```
3. Set your credentials and start the server:
   ```powershell
   $env:MINIO_ROOT_USER="nyayaeval-access"
   $env:MINIO_ROOT_PASSWORD="nyayaeval-secret-change-me"
   .\minio.exe server D:\minio\data --console-address ":9001"
   ```
   *(Keep this terminal open)*

#### 4) Start the Backend API (Terminal 3)
With Redis and MinIO running, open a third terminal to start the FastAPI backend. It will automatically detect Redis and MinIO on `localhost`.

```powershell
cd nyayaeval-sovereign\backend
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
   *(Keep this terminal open)*

> **Note:** The backend automatically uses SQLite (`nyayaeval_local.db`) when run locally via the provided `backend/.env` file.

#### 5) Start the Frontend UI (Terminal 4)
Finally, start the React frontend:

```powershell
cd nyayaeval-sovereign\frontend
npm install
npm run dev
```

You can now access the application at `http://localhost:5173`!

### 🔑 Mistral API fallback setup
When using API fallback for LLM extraction:

```env
LLM_FALLBACK_PROVIDER=mistral
LLM_FALLBACK_API_URL=https://api.mistral.ai/v1/chat/completions
LLM_FALLBACK_MODEL=mistral-small-latest
LLM_FALLBACK_API_KEY=<your_mistral_api_key>
```

> Important: if you run backend from the `backend/` directory, update `backend/.env` as well (that is the env file loaded in that run mode).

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

### 🧭 Exact UI flow for prototype demo
1. Open **Dashboard** → click **New Tender**.
2. Fill tender metadata and upload **one tender PDF**.
3. Open the created tender detail page.
4. Add **2-3 bidders** from the Demo Actions panel.
5. For each bidder, upload **one bidder PDF** (small files preferred for fast demo).
6. Click **Start Evaluation**.
7. Open **Eligibility Matrix** and **Review Queue** to present outputs.

### 📄 Which files to upload (and size guidance)
- Tender file: 1 procurement/RFP style PDF.
- Bidder files: bidder certificates/financial/experience PDFs.
- Suggested size for smooth demo: **1-5 pages per PDF**, ideally under **2 MB** each.
- Accepted format in current prototype: **PDF only**.

### 🔗 Ready-to-use demo documents (1 tender + 3 bids)
Use these exact links:

#### Tender (upload in “New Tender” page)
1. Government of India model tender document (Goods):  
   [https://eprocure.gov.in/cppp/sites/default/files/standard_biddingdocs/MTD%20Goods%20NIC.pdf](https://eprocure.gov.in/cppp/sites/default/files/standard_biddingdocs/MTD%20Goods%20NIC.pdf)

#### Bidder docs (upload one PDF per bidder)
1. 3i Infotech audited financial statement PDF:  
   [https://www.3i-infotech.com/wp-content/uploads/2024/10/Audited-Financial-Statement_3i-Infotech-Inc_31.03.2024.pdf](https://www.3i-infotech.com/wp-content/uploads/2024/10/Audited-Financial-Statement_3i-Infotech-Inc_31.03.2024.pdf)
2. Del Monte audited financial statements PDF:  
   [https://www.delmontefoods.com/sites/default/files/2024-08/Del%20Monte%20Foods%20Fiscal%202024%20Audited%20Financial%20Statements.pdf](https://www.delmontefoods.com/sites/default/files/2024-08/Del%20Monte%20Foods%20Fiscal%202024%20Audited%20Financial%20Statements.pdf)
3. JPMorgan audited financial statements PDF:  
   [https://www.jpmorganchase.com/content/dam/jpmc/jpmorgan-chase-and-co/investor-relations/documents/audited-financial-statements-2024.pdf](https://www.jpmorganchase.com/content/dam/jpmc/jpmorgan-chase-and-co/investor-relations/documents/audited-financial-statements-2024.pdf)

> Tip: for a faster UI demo, trim each bidder PDF to 2-5 pages before upload.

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
