@echo off
echo ========================================================
echo NyayaEval Sovereign - Prototype Demo Start
echo ========================================================

echo [1] Starting backend services with Docker Compose...
docker compose up -d --build api postgres redis minio clamav celery-worker-llm celery-worker-fraud celery-worker-reports celery-beat celery-flower

echo [2] Seeding the database with demo data...
timeout /t 10 /nobreak
docker compose exec api python /app/scripts/seed.py

echo [3] Installing frontend dependencies...
cd frontend
call npm install

echo [4] Starting the stunning frontend dashboard...
start http://localhost:5173
call npm run dev
