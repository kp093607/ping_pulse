<#
.SYNOPSIS
    Loads KEY=VALUE pairs from a .env file into the current PowerShell process environment.
    Zero external dependencies; compatible with PowerShell 5.1 and PowerShell 7+.
#>
param(
    [string]$EnvFile = ""
)

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = (Resolve-Path (Join-Path $ScriptDir "..\..")).Path

if ([string]::IsNullOrWhiteSpace($EnvFile)) {
    $EnvFile = Join-Path $ScriptDir ".env"
}

if (-not (Test-Path $EnvFile)) {
    Write-Host "[WARN] .env file not found at $EnvFile — using built-in defaults." -ForegroundColor Yellow
    return
}

Get-Content -Path $EnvFile -Encoding UTF8 | ForEach-Object {
    $line = $_.Trim()
    if ([string]::IsNullOrWhiteSpace($line) -or $line.StartsWith("#")) {
        return
    }
    $eqIdx = $line.IndexOf("=")
    if ($eqIdx -lt 1) {
        return
    }
    $key = $line.Substring(0, $eqIdx).Trim()
    $val = $line.Substring($eqIdx + 1).Trim()

    # Strip matching surrounding single or double quotes
    if (($val.StartsWith('"') -and $val.EndsWith('"')) -or ($val.StartsWith("'") -and $val.EndsWith("'"))) {
        if ($val.Length -ge 2) {
            $val = $val.Substring(1, $val.Length - 2)
        }
    }

    # Resolve relative SQLITE_PATH against repository root
    if ($key -eq "SQLITE_PATH" -and -not [string]::IsNullOrWhiteSpace($val)) {
        if (-not [System.IO.Path]::IsPathRooted($val)) {
            $val = Join-Path $RepoRoot $val
        }
    }

    Set-Item -Path ("Env:" + $key) -Value $val
}

Write-Host "[OK] Loaded environment from $EnvFile" -ForegroundColor DarkGray
