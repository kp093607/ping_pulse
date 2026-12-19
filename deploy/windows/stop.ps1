<#
.SYNOPSIS
    Stops PingPulse API (waitress) and scheduler processes cleanly using stored PIDs.
#>
$ErrorActionPreference = "Continue"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = (Resolve-Path (Join-Path $ScriptDir "..\..")).Path
$PidsDir = Join-Path $RepoRoot ".pids"

function Stop-TrackedProcess([string]$Name, [string]$PidFile) {
    if (-not (Test-Path $PidFile)) {
        Write-Host "[OK] $Name not running (no PID file)." -ForegroundColor DarkGray
        return
    }
    $pidRaw = (Get-Content $PidFile -ErrorAction SilentlyContinue | Select-Object -First 1)
    if ($pidRaw -match "^\d+$") {
        $targetPid = [int]$pidRaw
        $proc = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
        if ($proc) {
            Write-Host "==> Stopping $Name (PID $targetPid)..." -ForegroundColor Cyan
            try {
                Stop-Process -Id $targetPid -ErrorAction Stop
                $exited = $proc.WaitForExit(5000)
                if (-not $exited) {
                    Stop-Process -Id $targetPid -Force -ErrorAction SilentlyContinue
                }
                Write-Host "[OK] $Name stopped." -ForegroundColor Green
            } catch {
                Write-Host "[WARN] Could not stop $Name PID ${targetPid}: $_" -ForegroundColor Yellow
            }
        } else {
            Write-Host "[OK] $Name (PID $targetPid) was already stopped." -ForegroundColor DarkGray
        }
    }
    Remove-Item -Path $PidFile -Force -ErrorAction SilentlyContinue
}

Stop-TrackedProcess -Name "API (waitress)" -PidFile (Join-Path $PidsDir "api.pid")
Stop-TrackedProcess -Name "Scheduler"      -PidFile (Join-Path $PidsDir "scheduler.pid")
