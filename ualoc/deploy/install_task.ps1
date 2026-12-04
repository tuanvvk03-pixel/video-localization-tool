# Register UA Localizer as a scheduled task that starts with Windows, runs whether
# or not anyone is signed in, and restarts if it stops. Run once, in PowerShell
# opened as Administrator, from the repo folder:
#     powershell -ExecutionPolicy Bypass -File ualoc\deploy\install_task.ps1
# Remove:   Unregister-ScheduledTask -TaskName "UA Localizer" -Confirm:$false
$ErrorActionPreference = "Stop"
$name = "UA Localizer"
$script = Join-Path $PSScriptRoot "run_server.ps1"
$repo = Resolve-Path (Join-Path $PSScriptRoot "..\..")

if (-not (Test-Path (Join-Path $repo ".venv-ualoc\Scripts\python.exe"))) { throw "Missing .venv-ualoc: install first (see docs/19)." }
if (-not (Test-Path (Join-Path $repo "ualoc\.env"))) { throw "Missing ualoc\.env: copy ualoc\.env.example and fill it in." }

$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`"" -WorkingDirectory $repo
$trigger = New-ScheduledTaskTrigger -AtStartup
# S4U: runs under this account without storing its password and without the user
# being signed in. It is not SYSTEM on purpose: a web server should not run as SYSTEM.
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType S4U -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
    -MultipleInstances IgnoreNew

Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName $name
Start-Sleep -Seconds 8
try {
    $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 10 "http://127.0.0.1:8090/healthz"
    Write-Host "UA Localizer is running: $($r.Content)"
} catch {
    Write-Warning "Not answering yet on 127.0.0.1:8090. Check the newest log in $repo\ualoc_logs"
}
