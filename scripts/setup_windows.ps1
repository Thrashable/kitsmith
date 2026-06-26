$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "KitSmith setup"

function Require-Command($Name, $InstallHint) {
  if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
    throw "$Name is required. $InstallHint"
  }
}

Require-Command "node" "Install Node.js 20 or newer."
Require-Command "npm" "Install npm with Node.js."
Require-Command "python" "Install Python 3.10-3.14."
Require-Command "ffmpeg" "Install FFmpeg and add it to PATH."
Require-Command "ffprobe" "Install FFmpeg and add ffprobe to PATH."

if (-not (Test-Path ".venv\Scripts\python.exe")) {
  python -m venv .venv
}

& .\.venv\Scripts\python.exe -m pip install --upgrade pip setuptools wheel
& .\.venv\Scripts\python.exe -m pip install -e .\services\audio-worker

if ($env:KITSMITH_INSTALL_TORCH -eq "1") {
  Write-Host "Installing PyTorch. This can be a large download."
  & .\.venv\Scripts\python.exe -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128
}

npm install

New-Item -ItemType Directory -Force -Path ".kitsmith", ".kitsmith\projects", ".kitsmith\models" | Out-Null

Write-Host ""
Write-Host "Setup complete."
Write-Host "Run: powershell -ExecutionPolicy Bypass -File .\scripts\run_dev.ps1"

