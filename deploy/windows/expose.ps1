<#
.SYNOPSIS
    Exposes the local PingPulse server (http://localhost:8000) to the public internet
    using Cloudflare Tunnel (`cloudflared`) or `ngrok`.
#>
param(
    [ValidateSet("cloudflared", "ngrok")]
    [string]$Provider = "cloudflared",
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"

if ($Provider -eq "cloudflared") {
    $cf = Get-Command cloudflared -ErrorAction SilentlyContinue
    if (-not $cf) {
        Write-Host "[ERROR] cloudflared is not installed." -ForegroundColor Red
        Write-Host "Install via winget: winget install --id Cloudflare.cloudflared" -ForegroundColor Yellow
        Write-Host "Or download from:   https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/" -ForegroundColor Yellow
        exit 1
    }
    Write-Host "==> Starting Cloudflare Tunnel to http://localhost:$Port ..." -ForegroundColor Cyan
    Write-Host "Note: Free trycloudflare.com URLs change on restart. Add the hostname to DJANGO_ALLOWED_HOSTS & CSRF_TRUSTED_ORIGINS if needed." -ForegroundColor DarkGray
    & cloudflared tunnel --url "http://localhost:$Port"
} else {
    $ng = Get-Command ngrok -ErrorAction SilentlyContinue
    if (-not $ng) {
        Write-Host "[ERROR] ngrok is not installed." -ForegroundColor Red
        Write-Host "Install via winget: winget install --id Ngrok.Ngrok" -ForegroundColor Yellow
        Write-Host "Or download from:   https://ngrok.com/download" -ForegroundColor Yellow
        exit 1
    }
    Write-Host "==> Starting ngrok tunnel to http://localhost:$Port ..." -ForegroundColor Cyan
    Write-Host "Note: Free ngrok URLs change on restart. Add the hostname to DJANGO_ALLOWED_HOSTS & CSRF_TRUSTED_ORIGINS if needed." -ForegroundColor DarkGray
    & ngrok http $Port
}
