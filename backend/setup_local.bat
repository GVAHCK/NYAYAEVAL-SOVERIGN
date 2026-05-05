@echo off
echo ========================================
echo  NyayaEval Sovereign - Local Dev Setup
echo ========================================
echo.

echo [1/4] Uninstalling incorrect 'jose' package (Python 2 version)...
pip uninstall -y jose 2>nul
echo.

echo [2/4] Installing aiosqlite (async SQLite driver)...
pip install aiosqlite
echo.

echo [3/4] Installing python-multipart (required for file uploads)...
pip install python-multipart
echo.

echo [4/4] Ensuring python-jose[cryptography] is installed correctly...
pip install "python-jose[cryptography]"
echo.

echo ========================================
echo  Setup complete! Start the backend with:
echo    cd backend
echo    uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
echo ========================================
pause
