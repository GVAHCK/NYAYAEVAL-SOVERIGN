FROM python:3.11-slim as builder

WORKDIR /app

# System deps for OCR, PDF, and local LLM build support
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    cmake \
    pkg-config \
    libgomp1 \
    libopenblas-dev \
    tesseract-ocr \
    tesseract-ocr-eng \
    libgl1 \
    libglib2.0-0 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libcairo2 \
    libgdk-pixbuf-2.0-0 \
    ghostscript \
    poppler-utils \
    libmagic1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install with better pip configuration
COPY requirements.txt .
RUN pip install --no-cache-dir \
    --no-input \
    --disable-pip-version-check \
    --retries 3 \
    --default-timeout 100 \
    --progress-bar off \
    -r requirements.txt && \
    rm -rf /tmp/pip* /root/.cache/pip/*

FROM python:3.11-slim

WORKDIR /app

ENV LLM_MODEL_PATH=/models/mistral-7b-instruct-v0.2.Q4_K_M.gguf

# Install runtime-only system deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    tesseract-ocr \
    tesseract-ocr-eng \
    libgl1 \
    libglib2.0-0 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libcairo2 \
    libgdk-pixbuf-2.0-0 \
    ghostscript \
    poppler-utils \
    libmagic1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy installed Python packages from builder
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy alembic config and migrations from project root
COPY alembic.ini /app/alembic.ini
COPY alembic /app/alembic
COPY templates /app/templates

# Copy application code and demo scripts
COPY backend/app ./app
COPY backend /app/backend
COPY scripts /app/scripts

RUN mkdir -p /app/logs && useradd -m -u 1000 nyaya && chown -R nyaya:nyaya /app
USER nyaya

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
