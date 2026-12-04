# Start the UA Localizer web server and append its output to a daily log.
# Started by the scheduled task that install_task.ps1 creates; can also be run by hand.
$ErrorActionPreference = "Stop"
$repo = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$python = Join-Path $repo ".venv-ualoc\Scripts\python.exe"
$logDir = Join-Path $repo "ualoc_logs"
New-Item -ItemType Directory -Force $logDir | Out-Null

# Keep 30 days of logs.
Get-ChildItem $logDir -Filter "server-*.log" | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-30) } |
    Remove-Item -Force -ErrorAction SilentlyContinue

$log = Join-Path $logDir ("server-{0:yyyyMMdd}.log" -f (Get-Date))
Set-Location $repo
# cmd.exe for the redirection: PowerShell 5.1 would wrap every stderr line in an error record.
cmd.exe /c "`"$python`" -m ualoc.server >> `"$log`" 2>&1"
exit $LASTEXITCODE
