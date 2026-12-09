@echo off
rem Double-click to start Survey Hub. Safe to run again.
setlocal
cd /d "%~dp0"

where docker >nul 2>nul
if errorlevel 1 (
  echo Docker is not installed. Install Docker Desktop from https://www.docker.com/products/docker-desktop/ and run this again.
  pause
  exit /b 1
)
docker info >nul 2>nul
if errorlevel 1 (
  echo Docker is installed but not running. Open Docker Desktop, wait until it says it is running, then run this again.
  pause
  exit /b 1
)

if not exist .env (
  echo First run: creating .env with new random passwords.
  powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\make-env.ps1"
  if errorlevel 1 (
    echo Could not create .env.
    pause
    exit /b 1
  )
  echo Add your Anthropic API key to .env ^(ANTHROPIC_API_KEY=...^) if you want translations.
)

echo Building and starting Survey Hub. The first time takes several minutes.
docker compose up -d --build
if errorlevel 1 (
  echo Docker could not start the app. See the messages above.
  pause
  exit /b 1
)

echo Waiting for http://localhost:3000 ...
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\wait-for-app.ps1"
if errorlevel 1 (
  echo The app did not answer within 3 minutes. Run "docker compose logs" for details.
  pause
  exit /b 1
)
start "" http://localhost:3000
echo Survey Hub is running at http://localhost:3000
echo To stop it, double-click stop-windows.bat. Your data is kept.
pause
