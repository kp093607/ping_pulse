<#
.SYNOPSIS
    Starts PingPulse API (waitress serving API + React build) and scheduler in the background.
    Logs are written to logs\api.log and logs\scheduler.log.
#>
param(
    [int]$Port = 8000,
    [string]$BindHost = "127.0.0.1"
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = (Resolve-Path (Join-Path $ScriptDir "..\..")).Path
$BackendDir = Join-Path $RepoRoot "backend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
$WaitressExe = Join-Path $BackendDir ".venv\Scripts\waitress-serve.exe"
$LogsDir = Join-Path $RepoRoot "logs"
$PidsDir = Join-Path $RepoRoot ".pids"
$ApiPidFile = Join-Path $PidsDir "api.pid"
$SchedPidFile = Join-Path $PidsDir "scheduler.pid"
$ApiLog = Join-Path $LogsDir "api.log"
$ApiErr = Join-Path $LogsDir "api.err.log"
$SchedLog = Join-Path $LogsDir "scheduler.log"
$SchedErr = Join-Path $LogsDir "scheduler.err.log"

if (-not (Test-Path $VenvPython) -or -not (Test-Path $WaitressExe)) {
    Write-Host "[ERROR] Virtualenv or waitress not found. Run .\deploy\windows\setup.ps1 first." -ForegroundColor Red
    exit 1
}

foreach ($dir in @($LogsDir, $PidsDir)) {
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
}

# Stop stale processes cleanly if already recorded
function Test-RunningPid([string]$PidFile) {
    if (-not (Test-Path $PidFile)) { return $false }
    $pidVal = (Get-Content $PidFile -ErrorAction SilentlyContinue | Select-Object -First 1)
    if ($pidVal -match "^\d+$") {
        $proc = Get-Process -Id ([int]$pidVal) -ErrorAction SilentlyContinue
        return ($null -ne $proc)
    }
    return $false
}

if (Test-RunningPid $ApiPidFile) {
    Write-Host "[WARN] PingPulse API is already running (run stop.ps1 first to restart)." -ForegroundColor Yellow
    exit 0
}

# Load environment variables into current session (inherited by Start-Process children)
& (Join-Path $ScriptDir "load-env.ps1")
$env:SERVE_FRONTEND = "1"
$env:PYTHONUNBUFFERED = "1"
$env:PYTHONIOENCODING = "utf-8"

Write-Host "==> Starting PingPulse API (waitress) on http://${BindHost}:${Port} ..." -ForegroundColor Cyan
$apiProc = Start-Process -FilePath $WaitressExe `
    -ArgumentList @("--host=$BindHost", "--port=$Port", "--threads=6", "config.wsgi:application") `
    -WorkingDirectory $BackendDir `
    -RedirectStandardOutput $ApiLog `
    -RedirectStandardError $ApiErr `
    -WindowStyle Hidden `
    -PassThru
Set-Content -Path $ApiPidFile -Value $apiProc.Id -Encoding ASCII

Write-Host "==> Starting PingPulse Scheduler ..." -ForegroundColor Cyan
$schedProc = Start-Process -FilePath $VenvPython `
    -ArgumentList @("manage.py", "run_scheduler") `
    -WorkingDirectory $BackendDir `
    -RedirectStandardOutput $SchedLog `
    -RedirectStandardError $SchedErr `
    -WindowStyle Hidden `
    -PassThru
Set-Content -Path $SchedPidFile -Value $schedProc.Id -Encoding ASCII

Start-Sleep -Seconds 2

$apiAlive = Get-Process -Id $apiProc.Id -ErrorAction SilentlyContinue
$schedAlive = Get-Process -Id $schedProc.Id -ErrorAction SilentlyContinue

if (-not $apiAlive) {
    Write-Host "[ERROR] API exited unexpectedly. Check $ApiErr" -ForegroundColor Red
    exit 1
}
if (-not $schedAlive) {
    Write-Host "[WARN] Scheduler exited unexpectedly. Check $SchedErr" -ForegroundColor Yellow
}

Write-Host "[OK] API running        (PID $($apiProc.Id)) -> logs\api.log" -ForegroundColor Green
if ($schedAlive) {
    Write-Host "[OK] Scheduler running  (PID $($schedProc.Id)) -> logs\scheduler.log" -ForegroundColor Green
}
Write-Host ""
Write-Host "Open PingPulse at: http://${BindHost}:${Port}" -ForegroundColor Cyan
Write-Host "Health endpoint:   http://${BindHost}:${Port}/api/health/" -ForegroundColor DarkGray
Write-Host "Check status:      .\deploy\windows\status.ps1" -ForegroundColor DarkGray
