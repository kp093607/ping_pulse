<#
.SYNOPSIS
    Displays PingPulse process status and queries /api/health/.
#>
param(
    [int]$Port = 8000,
    [string]$BindHost = "127.0.0.1"
)

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = (Resolve-Path (Join-Path $ScriptDir "..\..")).Path
$PidsDir = Join-Path $RepoRoot ".pids"

function Show-ProcStatus([string]$Name, [string]$PidFile) {
    if (-not (Test-Path $PidFile)) {
        Write-Host ("{0,-18} : STOPPED" -f $Name) -ForegroundColor Red
        return
    }
    $pidRaw = (Get-Content $PidFile -ErrorAction SilentlyContinue | Select-Object -First 1)
    if ($pidRaw -match "^\d+$") {
        $proc = Get-Process -Id ([int]$pidRaw) -ErrorAction SilentlyContinue
        if ($proc) {
            Write-Host ("{0,-18} : RUNNING (PID {1})" -f $Name, $pidRaw) -ForegroundColor Green
            return
        }
    }
    Write-Host ("{0,-18} : STOPPED (stale PID file)" -f $Name) -ForegroundColor Yellow
}

Write-Host "=== PingPulse Status ===" -ForegroundColor Cyan
Show-ProcStatus -Name "API (waitress)" -PidFile (Join-Path $PidsDir "api.pid")
Show-ProcStatus -Name "Scheduler"      -PidFile (Join-Path $PidsDir "scheduler.pid")

Write-Host ""
Write-Host "Querying http://${BindHost}:${Port}/api/health/ ..." -ForegroundColor DarkGray
try {
    $resp = Invoke-WebRequest -Uri "http://${BindHost}:${Port}/api/health/" -UseBasicParsing -TimeoutSec 5
    Write-Host "[OK] HTTP $($resp.StatusCode)" -ForegroundColor Green
    Write-Host $resp.Content
} catch {
    if ($_.Exception.Response) {
        $code = [int]$_.Exception.Response.StatusCode
        $reader = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream())
        $body = $reader.ReadToEnd()
        Write-Host "[DEGRADED] HTTP $code" -ForegroundColor Yellow
        Write-Host $body
    } else {
        Write-Host "[UNREACHABLE] $($_.Exception.Message)" -ForegroundColor Red
    }
}
