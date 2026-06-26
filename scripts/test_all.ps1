$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".venv\Scripts\python.exe")) {
  throw "Missing .venv. Run scripts\setup_windows.ps1 first."
}

function Run-Step($Command, $Arguments) {
  & $Command @Arguments
  if ($LASTEXITCODE -ne 0) {
    throw "Command failed: $Command $($Arguments -join ' ')"
  }
}

& .\.venv\Scripts\python.exe -m kitsmith_worker.synthetic tests\fixtures\kitsmith_synthetic_song.wav
if ($LASTEXITCODE -ne 0) { throw "Synthetic fixture generation failed." }
Run-Step .\.venv\Scripts\python.exe @("-m", "pytest", "services\audio-worker\tests")
Run-Step npm @("run", "typecheck")
Run-Step npm @("run", "test", "-w", "apps/desktop", "--", "--run")
Run-Step npm @("run", "build")
Run-Step npm @("run", "e2e")
