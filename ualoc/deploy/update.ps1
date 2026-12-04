# Pull the latest code, update packages, restart the server. Run as Administrator
# from the repo folder:   powershell -ExecutionPolicy Bypass -File ualoc\deploy\update.ps1
# Jobs that were running are picked up again after the restart.
$ErrorActionPreference = "Stop"
$repo = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $repo
git pull --ff-only
if ($LASTEXITCODE -ne 0) { throw "git pull failed" }
& (Join-Path $repo ".venv-ualoc\Scripts\python.exe") -m pip install -q --disable-pip-version-check -r ualoc\requirements.txt
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
Stop-ScheduledTask -TaskName "UA Localizer"
# The venv's python.exe starts the real interpreter as a child with the same command
# line, so one of the two is often gone by the time we get to it: not an error.
Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" |
    Where-Object { $_.CommandLine -like "*-m ualoc.server*" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 2
Start-ScheduledTask -TaskName "UA Localizer"
Start-Sleep -Seconds 8
try {
    $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 10 "http://127.0.0.1:8090/healthz"
    Write-Host "Restarted. UA Localizer is running: $($r.Content)"
} catch {
    Write-Warning "Not answering yet on 127.0.0.1:8090. Check the newest log in $repo\ualoc_logs"
}
