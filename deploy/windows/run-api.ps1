<#
.SYNOPSIS
    Foreground runner for PingPulse API (waitress). Used by Task Scheduler.
#>
param(
    [int]$Port = 8000,
    [string]$BindHost = "127.0.0.1"
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = (Resolve-Path (Join-Path $ScriptDir "..\..")).Path
$BackendDir = Join-Path $RepoRoot "backend"
$WaitressExe = Join-Path $BackendDir ".venv\Scripts\waitress-serve.exe"

& (Join-Path $ScriptDir "load-env.ps1")
$env:SERVE_FRONTEND = "1"
$env:PYTHONUNBUFFERED = "1"
$env:PYTHONIOENCODING = "utf-8"

Set-Location $BackendDir
& $WaitressExe "--host=$BindHost" "--port=$Port" "--threads=6" "config.wsgi:application"
