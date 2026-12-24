$ErrorActionPreference = "Stop"
$RepoRoot = "E:\ooty-hacks-2026-regression"
$VenvPy = "E:\OotyHacks2026\.venv\Scripts\python.exe"

if (-not (Test-Path $VenvPy)) {
    throw "Python venv not found: $VenvPy"
}

function Test-PortListening([int]$Port) {
    return [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

function Wait-Health([string]$Url, [string]$Label, [int]$Retries = 20) {
    for ($attempt = 1; $attempt -le $Retries; $attempt++) {
        try {
            Invoke-RestMethod -Uri $Url -TimeoutSec 2 | Out-Null
            Write-Host "[OK] $Label" -ForegroundColor Green
            return $true
        } catch {
            Start-Sleep -Seconds 1
        }
    }
    Write-Host "[WARN] $Label not responding yet: $Url" -ForegroundColor Yellow
    return $false
}

if (Test-PortListening 8000) {
    Write-Host "Backend already listening on 8000; skipping." -ForegroundColor Yellow
} else {
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$RepoRoot'; & '$VenvPy' -m uvicorn backend.main:app --host 127.0.0.1 --port 8000"
}

if (Test-PortListening 8001) {
    Write-Host "AI service already listening on 8001; skipping." -ForegroundColor Yellow
} else {
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$RepoRoot'; & '$VenvPy' -m uvicorn --app-dir '$RepoRoot\ai-service' main:app --host 127.0.0.1 --port 8001"
}

if (Test-PortListening 5173) {
    Write-Host "Frontend already listening on 5173; skipping." -ForegroundColor Yellow
} else {
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$RepoRoot\frontend'; npm.cmd run dev -- --host 127.0.0.1 --port 5173"
}

Write-Host "Checking service health..." -ForegroundColor Cyan
Wait-Health "http://127.0.0.1:8000/health" "Backend API" | Out-Null
Wait-Health "http://127.0.0.1:8001/health" "AI service" | Out-Null
Wait-Health "http://127.0.0.1:5173" "Frontend" | Out-Null

Write-Host "Open http://127.0.0.1:5173" -ForegroundColor Cyan
