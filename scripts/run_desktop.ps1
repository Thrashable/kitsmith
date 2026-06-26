$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".venv\Scripts\python.exe")) {
  throw "Missing .venv. Run scripts\setup_windows.ps1 first."
}

$DesktopExe = Join-Path $Root "apps\desktop\src-tauri\target\release\kitsmith.exe"
if (-not (Test-Path $DesktopExe)) {
  Write-Host "Native executable not found. Building it now..."
  & .\scripts\build_windows.ps1
  if ($LASTEXITCODE -ne 0) {
    throw "Native desktop build failed."
  }
}

New-Item -ItemType Directory -Force -Path ".kitsmith\logs" | Out-Null

foreach ($ownerPid in (Get-NetTCPConnection -LocalPort 8766 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique)) {
  if ($ownerPid -and $ownerPid -ne 0) {
    Stop-Process -Id $ownerPid -Force -ErrorAction SilentlyContinue
  }
}

$Worker = Start-Process -FilePath "powershell" -ArgumentList @(
  "-NoProfile",
  "-ExecutionPolicy", "Bypass",
  "-Command",
  "Set-Location '$Root'; node .\server\node_worker.mjs *> .\.kitsmith\logs\worker.log"
) -WindowStyle Hidden -PassThru

Start-Sleep -Seconds 2

$Desktop = Start-Process -FilePath $DesktopExe -WorkingDirectory (Split-Path -Parent $DesktopExe) -PassThru

Write-Host "KitSmith worker PID: $($Worker.Id)"
Write-Host "KitSmith desktop PID: $($Desktop.Id)"
Write-Host "Worker: http://127.0.0.1:8766"
Write-Host "Installer artifacts:"
Write-Host "  apps\desktop\src-tauri\target\release\bundle\msi\KitSmith_0.1.0_x64_en-US.msi"
Write-Host "  apps\desktop\src-tauri\target\release\bundle\nsis\KitSmith_0.1.0_x64-setup.exe"
