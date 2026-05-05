@echo off
echo ========================================================
echo NyayaEval Sovereign - Startup Script
echo ========================================================

echo.
echo [1/4] Starting infrastructure (Postgres, Redis, MinIO)...
docker compose up -d postgres redis minio clamav
if %ERRORLEVEL% NEQ 0 (
    echo Error starting infrastructure.
    pause
    exit /b %ERRORLEVEL%
)

echo.
echo [2/4] Waiting 10 seconds for databases to initialize...
timeout /t 10 /nobreak >nul

echo.
echo [3/4] Running database migrations and seeding mock data...
:: Run seed script using the backend API container. We mount the root directory so scripts/seed.py and tests/fixtures are available.
docker compose run --rm -v "%cd%\scripts:/app/scripts" -v "%cd%\tests:/app/tests" api python scripts/seed.py
if %ERRORLEVEL% NEQ 0 (
    echo Error running migrations/seed.
    pause
    exit /b %ERRORLEVEL%
)

echo.
echo [4/4] Starting API, Celery Workers, and Frontend...
docker compose up -d
if %ERRORLEVEL% NEQ 0 (
    echo Error starting services.
    pause
    exit /b %ERRORLEVEL%
)

echo.
echo ========================================================
echo SUCCESS! All services are starting up in the background.
echo.
echo The application will be available at: http://localhost
echo.
echo [!] Authentication is disabled for the Prototype Showcase.
echo ========================================================
pause
