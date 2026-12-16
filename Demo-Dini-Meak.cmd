@echo off
cd /d "%~dp0"
docker info >nul 2>&1
if errorlevel 1 (
  echo Open Docker Desktop and wait until it is ready.
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\demo-lan.ps1
if errorlevel 1 (
  echo Network setup unavailable. Trying the local demo.
  docker compose -f compose.deploy.yaml up -d --no-build --wait web
  if errorlevel 1 (
    pause
    exit /b 1
  )
)
python scripts\demo-show.py
if errorlevel 1 pause
