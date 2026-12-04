# Pull the latest code, update packages, restart the server. Run as Administrator
# from the repo folder:   powershell -ExecutionPolicy Bypass -File ualoc\deploy\update.ps1
# Jobs that were running are picked up again after the restart.
$ErrorActionPreference = "Stop"
$repo = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $repo
git pull --ff-only
if ($LASTEXITCODE -ne 0) { throw "git pull failed" }
& (Join-Path $repo ".venv-ualoc\Scripts\python.exe") -m pip install -q -r ualoc\requirements.txt
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
Stop-ScheduledTask -TaskName "UA Localizer"
Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" |
    Where-Object { $_.CommandLine -like "*-m ualoc.server*" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Start-ScheduledTask -TaskName "UA Localizer"
Write-Host "Restarted. Check http://127.0.0.1:8090/healthz"
