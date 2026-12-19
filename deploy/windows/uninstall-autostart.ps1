<#
.SYNOPSIS
    Removes PingPulse auto-start tasks from Windows Task Scheduler.
#>
$ErrorActionPreference = "Continue"

foreach ($name in @("PingPulse-API", "PingPulse-Scheduler")) {
    $task = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
    if ($task) {
        Stop-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
        Unregister-ScheduledTask -TaskName $name -Confirm:$false
        Write-Host "[OK] Removed task: $name" -ForegroundColor Green
    } else {
        Write-Host "[OK] Task not registered: $name" -ForegroundColor DarkGray
    }
}
