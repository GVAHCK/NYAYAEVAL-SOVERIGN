# Stage 1: Builder — install dependencies
FROM python:3.11-slim AS builder

WORKDIR /build

RUN pip install --no-cache-dir poetry==1.8.3

COPY pyproject.toml ./

# Generate poetry.lock if missing, then export
RUN poetry config virtualenvs.create false \
    && poetry lock --no-interaction \
    && poetry export --without-hashes -f requirements.txt -o requirements.txt

# Stage 2: Runtime
FROM python:3.11-slim

WORKDIR /app

# System deps for OCR + PDF + WeasyPrint
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libcairo2 \
    libgdk-pixbuf2.0-0 \
    ghostscript \
    poppler-utils \
    libmagic1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements from builder
COPY --from=builder /build/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy alembic config and migrations
COPY ../alembic.ini /app/alembic.ini
COPY ../alembic /app/alembic
COPY ../templates /app/templates

# Copy application code
COPY . .

# Create non-root user
RUN useradd -m -u 1000 nyaya && chown -R nyaya:nyaya /app
USER nyaya

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
