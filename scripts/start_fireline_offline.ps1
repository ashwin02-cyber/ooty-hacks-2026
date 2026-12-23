# FIRELINE + THE BLACKOUT — Offline Local Startup Script
# Launches Backend (8000), AI Service (8001), and React/Vite Frontend (5173)

$ErrorActionPreference = "Stop"
$RepoRoot = "E:\ooty-hacks-2026-regression"
$VenvPy = "E:\OotyHacks2026\.venv\Scripts\python.exe"

Write-Host "Starting FIRELINE Backend (port 8000)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$RepoRoot'; & '$VenvPy' -m uvicorn backend.main:app --host 127.0.0.1 --port 8000"

Write-Host "Starting AI/ML Service (port 8001)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$RepoRoot'; & '$VenvPy' -m uvicorn --app-dir '$RepoRoot\ai-service' main:app --host 127.0.0.1 --port 8001"

Write-Host "Starting React/Vite Frontend (port 5173)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$RepoRoot\frontend'; npm.cmd run dev -- --host 127.0.0.1 --port 5173"

Write-Host "All 3 services launched. Open http://127.0.0.1:5173" -ForegroundColor Cyan
