<#
.SYNOPSIS
    Foreground runner for PingPulse Scheduler. Used by Task Scheduler.
#>
$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = (Resolve-Path (Join-Path $ScriptDir "..\..")).Path
$BackendDir = Join-Path $RepoRoot "backend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"

& (Join-Path $ScriptDir "load-env.ps1")
$env:PYTHONUNBUFFERED = "1"
$env:PYTHONIOENCODING = "utf-8"

Set-Location $BackendDir
& $VenvPython "manage.py" "run_scheduler"
