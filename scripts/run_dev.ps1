$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".venv\Scripts\python.exe")) {
  throw "Missing .venv. Run scripts\setup_windows.ps1 first."
}

New-Item -ItemType Directory -Force -Path ".kitsmith\logs" | Out-Null

$Worker = Start-Process -FilePath "powershell" -ArgumentList @(
  "-NoProfile",
  "-ExecutionPolicy", "Bypass",
  "-Command",
  "Set-Location '$Root'; node .\server\node_worker.mjs *> .\.kitsmith\logs\worker.log"
) -WindowStyle Hidden -PassThru

Start-Sleep -Seconds 2

$Ui = Start-Process -FilePath "powershell" -ArgumentList @(
  "-NoProfile",
  "-ExecutionPolicy", "Bypass",
  "-Command",
  "Set-Location '$Root'; npm run build *> .\.kitsmith\logs\desktop-build.log; node .\server\static_ui.mjs *> .\.kitsmith\logs\desktop.log"
) -WindowStyle Hidden -PassThru

Write-Host "KitSmith worker PID: $($Worker.Id)"
Write-Host "KitSmith UI PID: $($Ui.Id)"
Write-Host "Open: http://localhost:5173"
Write-Host "Logs: .kitsmith\logs\worker.log and .kitsmith\logs\desktop.log"

Start-Process "http://localhost:5173"
