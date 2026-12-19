<#
.SYNOPSIS
    First-time / idempotent setup for PingPulse on Windows 10/11 (PowerShell 5.1 & 7+).
    If blocked by execution policy, run:
        Set-ExecutionPolicy -Scope Process Bypass
        .\deploy\windows\setup.ps1
#>
param(
    [switch]$SeedDemo
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = (Resolve-Path (Join-Path $ScriptDir "..\..")).Path
$BackendDir = Join-Path $RepoRoot "backend"
$FrontendDir = Join-Path $RepoRoot "frontend"
$VenvDir = Join-Path $BackendDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$VenvPip = Join-Path $VenvDir "Scripts\pip.exe"
$DataDir = Join-Path $RepoRoot "data"
$LogsDir = Join-Path $RepoRoot "logs"
$BackupsDir = Join-Path $RepoRoot "backups"
$PidsDir = Join-Path $RepoRoot ".pids"
$EnvFile = Join-Path $ScriptDir ".env"
$EnvExample = Join-Path $ScriptDir ".env.example"

Write-Host "=== PingPulse Windows Setup ===" -ForegroundColor Cyan

# 1. Verify Python 3.11+
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    Write-Host "[ERROR] Python is not installed or not in PATH." -ForegroundColor Red
    Write-Host "Install Python 3.11+ from https://www.python.org/downloads/windows/ (check 'Add python.exe to PATH')." -ForegroundColor Yellow
    exit 1
}
$pyVerRaw = & python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
$pyParts = $pyVerRaw.Split(".")
if ([int]$pyParts[0] -lt 3 -or ([int]$pyParts[0] -eq 3 -and [int]$pyParts[1] -lt 11)) {
    Write-Host "[ERROR] Python $pyVerRaw detected; Python 3.11+ is required." -ForegroundColor Red
    Write-Host "Download Python 3.11+ from https://www.python.org/downloads/windows/" -ForegroundColor Yellow
    exit 1
}
Write-Host "[OK] Python $pyVerRaw detected" -ForegroundColor Green

# 2. Verify Node 18+
$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
if (-not $nodeCmd) {
    Write-Host "[ERROR] Node.js is not installed or not in PATH." -ForegroundColor Red
    Write-Host "Install Node.js 18+ LTS from https://nodejs.org/" -ForegroundColor Yellow
    exit 1
}
$nodeVerRaw = (& node --version).TrimStart("v")
$nodeMajor = [int]($nodeVerRaw.Split(".")[0])
if ($nodeMajor -lt 18) {
    Write-Host "[ERROR] Node.js v$nodeVerRaw detected; Node 18+ is required." -ForegroundColor Red
    Write-Host "Download Node.js LTS from https://nodejs.org/" -ForegroundColor Yellow
    exit 1
}
Write-Host "[OK] Node.js v$nodeVerRaw detected" -ForegroundColor Green

# 3. Create persistent folders
foreach ($dir in @($DataDir, $LogsDir, $BackupsDir, $PidsDir)) {
    if (-not (Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
}
Write-Host "[OK] Runtime folders ready (data, logs, backups, .pids)" -ForegroundColor Green

# 4. Create .env with generated secret key if missing
if (-not (Test-Path $EnvFile)) {
    Copy-Item $EnvExample $EnvFile
    $secret = & python -c "import secrets; print(secrets.token_urlsafe(50))"
    $content = Get-Content -Path $EnvFile -Encoding UTF8 -Raw
    $content = $content.Replace("REPLACE_WITH_LONG_RANDOM_SECRET_KEY", $secret.Trim())
    Set-Content -Path $EnvFile -Value $content -Encoding UTF8 -NoNewline
    Write-Host "[OK] Created $EnvFile with a fresh random DJANGO_SECRET_KEY" -ForegroundColor Green
} else {
    Write-Host "[OK] Existing $EnvFile preserved" -ForegroundColor DarkGray
}

# 5. Create virtualenv and install requirements
if (-not (Test-Path $VenvPython)) {
    Write-Host "==> Creating Python virtual environment..." -ForegroundColor Cyan
    & python -m venv $VenvDir
}
Write-Host "==> Installing backend & deployment Python packages..." -ForegroundColor Cyan
& $VenvPip install -r (Join-Path $BackendDir "requirements.txt") -q
if ($LASTEXITCODE -ne 0) { throw "Failed to install backend/requirements.txt" }
& $VenvPip install -r (Join-Path $RepoRoot "deploy\requirements-deploy.txt") -q
if ($LASTEXITCODE -ne 0) { throw "Failed to install deploy/requirements-deploy.txt" }
Write-Host "[OK] Python packages installed (django, djangorestframework, pymongo, waitress)" -ForegroundColor Green

# 6. Install npm dependencies & build React frontend
Write-Host "==> Installing frontend npm packages and building production bundle..." -ForegroundColor Cyan
Push-Location $FrontendDir
try {
    & npm install --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw "npm install failed" }
    & npm run build
    if ($LASTEXITCODE -ne 0) { throw "npm run build failed" }
} finally {
    Pop-Location
}
Write-Host "[OK] Frontend built at frontend\dist" -ForegroundColor Green

# 7. Load .env and run Django migrations
& (Join-Path $ScriptDir "load-env.ps1") -EnvFile $EnvFile
Write-Host "==> Applying SQLite migrations..." -ForegroundColor Cyan
& $VenvPython (Join-Path $BackendDir "manage.py") migrate --noinput
if ($LASTEXITCODE -ne 0) { throw "Django migrate failed" }
Write-Host "[OK] Database migrations applied" -ForegroundColor Green

# 8. Optional demo seed
if ($SeedDemo) {
    Write-Host "==> Seeding demo data..." -ForegroundColor Cyan
    & $VenvPython (Join-Path $BackendDir "manage.py") seed_demo
}

Write-Host ""
Write-Host "Setup complete!" -ForegroundColor Green
Write-Host "Next step: .\deploy\windows\start.ps1" -ForegroundColor Cyan
Write-Host "Optional:  .\deploy\windows\setup.ps1 -SeedDemo  (creates demo / demo12345)" -ForegroundColor DarkGray
