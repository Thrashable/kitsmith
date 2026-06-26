# KitSmith Agent Guide

## Architecture Map

- `apps/desktop` - React, TypeScript, Vite, and Tauri 2 desktop shell configuration.
- `services/audio-worker` - Python audio worker, SQLite storage, DSP pipeline, providers, reports, and exports.
- `server/node_worker.mjs` - local Windows HTTP bridge used by the UI; it invokes the Python CLI and spawns pipeline jobs.
- `packages/contracts` - Shared TypeScript contracts matching the worker JSON API.
- `packages/ui` - Reusable UI helpers/components for the desktop app.
- `docs` - Architecture, pipeline, model, privacy, rights, and Windows troubleshooting notes.
- `scripts` - Windows setup, development, testing, and build entrypoints.
- `tests/fixtures` - Deterministic generated audio fixtures, not copyrighted songs.

## Commands

- Setup: `powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1`
- Run dev app and worker: `powershell -ExecutionPolicy Bypass -File .\scripts\run_dev.ps1`
- Test everything: `powershell -ExecutionPolicy Bypass -File .\scripts\test_all.ps1`
- Build: `powershell -ExecutionPolicy Bypass -File .\scripts\build_windows.ps1`

## Coding Standards

- Keep audio processing deterministic for the same input, settings, and pipeline version.
- Store paths as app-managed absolute paths in SQLite, but never trust user-provided paths for file serving or export.
- Keep the JSON API contract versioned.
- Every artifact needs a source label: extracted, cleaned extraction, recreated, user-library match, estimated MIDI, or analysis only.
- Never claim exact original samples, presets, plugins, or settings.
- Avoid hidden network access. Large model downloads require explicit user action.

## Test Commands

- Python unit/integration: `.\.venv\Scripts\python -m pytest services\audio-worker\tests`
- Frontend unit: `npm run test -w apps/desktop`
- Type check: `npm run typecheck`
- Production UI build: `npm run build -w apps/desktop`

## Environment Rules

- Use `.venv` for Python packages.
- Keep `.kitsmith`, `.venv`, `node_modules`, model caches, generated projects, and exports out of Git.
- FFmpeg/ffprobe must be discoverable on PATH.
- CUDA can only be reported as active when PyTorch confirms CUDA and a provider actually uses it.

## Model Download Policy

- Model weights are never committed.
- Model downloads are opt-in and must show model name, source, size when known, license, and checksum when available.
- If a model is unavailable, the app must continue with the best installed provider and clearly report reduced separation quality.

## Definition Of Done

- The worker processes the synthetic fixture end to end.
- The UI runs against the live worker and renders real project/job results.
- ZIP export structure matches the product spec.
- Tests and builds have been run, and failures are either fixed or documented as unavoidable.
- The app is launched and left open for review.
