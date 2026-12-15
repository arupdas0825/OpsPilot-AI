@echo off
setlocal
cd /d "%~dp0"
if /i "%~1"=="--native" goto native
where docker >nul 2>nul
if errorlevel 1 goto native
if not exist .env copy .env.example .env >nul
docker compose up --build -d --wait
if errorlevel 1 (
 echo Start Docker Desktop or run run.bat --native from a terminal.
 pause
 exit /b 1
)
docker compose port opspilot 8000
for /f "tokens=2 delims==" %%P in ('findstr /b PORT= .env') do start "" "http://127.0.0.1:%%P/"
exit /b 0
:native
pushd frontend
call npm ci --no-audit --no-fund && call npm run build
if errorlevel 1 (
 popd
 echo Frontend build failed. Install Node.js 24 and retry.
 pause
 exit /b 1
)
popd
if not exist .venv\Scripts\python.exe (
 py -3.12 -m venv .venv 2>nul || python -m venv .venv
)
if errorlevel 1 (
 echo Install 64-bit Python 3.12+ and ensure python is on PATH.
 pause
 exit /b 1
)
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
if errorlevel 1 (
 pause
 exit /b 1
)
cd backend
echo Open http://127.0.0.1:8000 after application startup completes.
..\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
pause
