# KitSmith Build Plan

## Scope

Build KitSmith as a local-first Windows desktop product with a browser-accessible development UI, a Python audio worker, persistent projects/jobs, real DSP analysis, export packaging, and a Tauri 2 shell configuration.

## Implementation Sequence

1. Establish a clean monorepo under this folder with `apps/desktop`, `services/audio-worker`, `packages/contracts`, `packages/ui`, `docs`, `scripts`, and `tests/fixtures`.
2. Build the Python worker around FastAPI, SQLite, FFmpeg/ffprobe, NumPy/SciPy/SoundFile/librosa, and optional PyTorch CUDA diagnostics.
3. Implement a provider-based separation layer:
   - `dsp-lite` is always available and performs deterministic local source approximation, mixture consistency, and vocal-excluded instrumental output.
   - `external-ml` is a registry slot for user-approved model downloads through maintained tools such as audio-separator or compatible RoFormer providers.
4. Implement the production pipeline: validate, decode, separate, analyze tempo/key/sections, slice one-shots and loops, create MIDI, generate recipes/recreated WAVs, index optional local sample folders, report, and ZIP export.
5. Build the React/Vite UI against live worker APIs: upload, rights acknowledgement, progress, cancel/retry, result tabs, audio previews, diagnostics, and export.
6. Add scripts for Windows setup, development, testing, and build.
7. Generate deterministic synthetic fixture audio and validate the full workflow through unit, integration, frontend, and end-to-end smoke checks.
8. Launch the finished app and leave it open for review.

## Implemented Runtime

- `server/node_worker.mjs` is the local HTTP bridge used by the UI. It accepts uploads, persists projects through the Python CLI, starts background processing, exposes diagnostics, serves previews/downloads, and avoids Windows response-body stalls observed with Python HTTP servers on this machine.
- `server/static_ui.mjs` serves the production Vite build and injects the selected worker URL at runtime.
- Default review ports are UI `5173` and worker `8766`.
- Automated E2E ports are UI `5873` and worker `8866`.

## Current Machine Findings

- OS: Windows 11 Home.
- CPU/RAM: Intel Core Ultra 9 275HX, about 32 GB RAM.
- GPU: NVIDIA GeForce RTX 5080 Laptop GPU, driver 591.91, CUDA driver API 13.1, about 16 GB VRAM.
- Node/npm: Node 24.14.0, npm 11.9.0.
- Python: Python 3.12.10 only.
- FFmpeg/ffprobe: installed and on PATH.
- Installed during build: PyTorch `2.11.0+cu128`, Rustup/Cargo, Visual Studio Build Tools 2022 with C++ tools, Tauri CLI.
- Missing/not bundled: high-quality external ML separation weights.

## Risk Register

| Risk | Mitigation |
| --- | --- |
| Native Windows packaging requires Rust/Cargo and MSVC C++ tools. | Installed Rustup and Visual Studio Build Tools 2022; `scripts\build_windows.ps1` now auto-loads the VS developer environment when present. |
| Full six-stem ML separation models are large and may require explicit user approval/license review. | Ship a real local `dsp-lite` provider for smoke tests and a model registry/download path that never silently downloads large weights. |
| PyTorch CUDA support for RTX 50-series depends on current wheel availability. | Installed official CUDA 12.8 PyTorch wheel; worker diagnostics report CUDA active on the RTX 5080. |
| Browser development UI cannot capture WASAPI loopback directly. | Implement upload fully and microphone capture beta in the web UI; document WASAPI loopback as a native shell follow-up guarded by platform diagnostics. |
| Automatic MIDI from arbitrary mixed music can be unreliable. | Use confidence thresholds, skip or label uncertain MIDI, and always preserve confidence metadata. |

## Quality Gates

- No production path uses fabricated analysis data.
- Upload workflow produces a persistent SQLite project/job.
- Synthetic fixture smoke test creates stems, one-shots, loops, MIDI, reports, and ZIP export.
- Vocals are excluded from default export.
- Errors are persisted and surfaced with user-facing diagnostics.
- Tests and build commands are documented and executed before completion.

## Latest Verification

Executed `powershell -ExecutionPolicy Bypass -File .\scripts\test_all.ps1` on 2026-06-19. Passing gates:

- Python worker tests: 3 passed, including full pipeline and provider registry validation.
- TypeScript type checks: passed for contracts, UI package, and desktop app.
- Vitest frontend test: 1 passed.
- Production Vite build: passed.
- Playwright browser E2E: uploaded the synthetic WAV, processed a job, rendered results, and reached a valid ZIP export link.
- Native Windows build: `scripts\build_windows.ps1` produced MSI and NSIS installer bundles.
- CUDA diagnostics: PyTorch `2.11.0+cu128`, `cudaAvailable: true`, NVIDIA GeForce RTX 5080 Laptop GPU.
- Dependency audit: `npm audit` reports 0 vulnerabilities.
