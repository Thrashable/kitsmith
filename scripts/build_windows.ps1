$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$CargoBin = Join-Path $env:USERPROFILE ".cargo\bin"
if (Test-Path $CargoBin) {
  $env:Path = "$CargoBin;$env:Path"
}

function Find-VsDevCmd {
  $VsWhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
  if (Test-Path $VsWhere) {
    $InstallPath = & $VsWhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if ($InstallPath) {
      $Candidate = Join-Path $InstallPath "Common7\Tools\VsDevCmd.bat"
      if (Test-Path $Candidate) { return $Candidate }
    }
  }
  $Fallback = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat"
  if (Test-Path $Fallback) { return $Fallback }
  return $null
}

if ((Get-Command cargo -ErrorAction SilentlyContinue) -and
    -not (Get-Command link.exe -ErrorAction SilentlyContinue) -and
    $env:KITSMITH_IN_VSDEV -ne "1") {
  $VsDevCmd = Find-VsDevCmd
  if ($VsDevCmd) {
    Write-Host "Loading Visual Studio C++ build tools..."
    $Helper = Join-Path $Root ".kitsmith\run-vsdev-build.cmd"
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Helper) | Out-Null
    @"
@echo off
call "$VsDevCmd" -arch=x64
set KITSMITH_IN_VSDEV=1
set "PATH=%USERPROFILE%\.cargo\bin;%PATH%"
powershell -NoProfile -ExecutionPolicy Bypass -File "$PSCommandPath"
exit /b %ERRORLEVEL%
"@ | Set-Content -Encoding ASCII -Path $Helper
    & cmd.exe /d /s /c "`"$Helper`""
    exit $LASTEXITCODE
  }
}

npm run build
if ($LASTEXITCODE -ne 0) {
  throw "Web build failed."
}

if (Get-Command cargo -ErrorAction SilentlyContinue) {
  npm run tauri:build -w apps/desktop
  if ($LASTEXITCODE -ne 0) {
    throw "Tauri native package build failed."
  }
} else {
  Write-Warning "Rust/Cargo is not installed, so the Tauri native package was skipped."
  Write-Warning "Install Rust with rustup, rerun setup, then run this script again for the Windows desktop package."
}
