# Windows Troubleshooting

## FFmpeg Missing

Install FFmpeg and ensure both `ffmpeg.exe` and `ffprobe.exe` are on PATH. Run:

```powershell
ffmpeg -version
ffprobe -version
```

## Python Dependencies

Run:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
```

The setup script creates `.venv` and installs the worker package.

## CUDA Diagnostics

Run:

```powershell
nvidia-smi
.\.venv\Scripts\python.exe -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

If PyTorch is not installed, set `KITSMITH_INSTALL_TORCH=1` before setup to install the CUDA wheel configured in `scripts/setup_windows.ps1`.
On the inspected PC, `nvidia-smi` reports an NVIDIA GeForce RTX 5080 Laptop GPU with driver 591.91 and CUDA driver API 13.1. After installing PyTorch `2.11.0+cu128`, KitSmith diagnostics report `cudaAvailable: true`.

## Tauri Build

Rust/Cargo are required for the native Windows package. Install Rust with rustup, then run:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_windows.ps1
```

Without Cargo, the Vite development UI remains available.
When Visual Studio Build Tools with the C++ workload are installed, `scripts\build_windows.ps1` automatically loads `VsDevCmd.bat` if `link.exe` is not already on PATH.

## Native Desktop Review

After the native build succeeds, run:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_desktop.ps1
```

This starts the local worker bridge and opens the compiled Tauri desktop executable.

## Port Conflicts

Normal review uses `http://localhost:5173` and worker `http://127.0.0.1:8766`. The E2E smoke test uses `5873` and `8866` so it can run while the review app is already open.
