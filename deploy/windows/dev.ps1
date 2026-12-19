<#
.SYNOPSIS
    Starts Django runserver, run_scheduler, and Vite dev server in separate windows for local development.
#>
$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = (Resolve-Path (Join-Path $ScriptDir "..\..")).Path
$BackendDir = Join-Path $RepoRoot "backend"
$FrontendDir = Join-Path $RepoRoot "frontend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "[ERROR] Virtualenv not found at $VenvPython. Run .\deploy\windows\setup.ps1 first." -ForegroundColor Red
    exit 1
}

$psExe = (Get-Process -Id $PID).Path

Write-Host "==> Opening PingPulse dev windows (API, Scheduler, Vite)..." -ForegroundColor Cyan

Start-Process -FilePath $psExe -ArgumentList @(
    "-NoExit", "-ExecutionPolicy", "Bypass", "-Command",
    "Set-Location '$BackendDir'; `$env:DJANGO_DEBUG='True'; `$env:ALLOW_PRIVATE_TARGETS='True'; `$env:SERVE_FRONTEND='0'; Write-Host 'PingPulse API (dev)' -ForegroundColor Cyan; & '$VenvPython' manage.py runserver 127.0.0.1:8000"
)

Start-Process -FilePath $psExe -ArgumentList @(
    "-NoExit", "-ExecutionPolicy", "Bypass", "-Command",
    "Set-Location '$BackendDir'; `$env:ALLOW_PRIVATE_TARGETS='True'; `$env:PYTHONUNBUFFERED='1'; Write-Host 'PingPulse Scheduler (dev)' -ForegroundColor Cyan; & '$VenvPython' manage.py run_scheduler"
)

Start-Process -FilePath $psExe -ArgumentList @(
    "-NoExit", "-ExecutionPolicy", "Bypass", "-Command",
    "Set-Location '$FrontendDir'; Write-Host 'PingPulse Frontend (Vite)' -ForegroundColor Cyan; npm run dev"
)

Write-Host "[OK] Dev windows launched. Frontend: http://localhost:5173" -ForegroundColor Green
