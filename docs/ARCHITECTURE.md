# KitSmith Architecture

KitSmith is split into a desktop UI and a local audio worker.

## Desktop

- `apps/desktop` uses React, TypeScript, Vite, and a Tauri 2 shell.
- During development it runs at `http://localhost:5173`.
- The UI talks only to the local worker at `http://127.0.0.1:8765`.
- Project/job state is read from the worker; production UI paths do not use fabricated progress or analysis data.

## Worker And Local API

- `services/audio-worker` is the Python audio/DSP worker and owns SQLite/project processing.
- `server/node_worker.mjs` is the Windows runtime HTTP bridge used by the UI.
- The bridge accepts uploads, calls the Python CLI for project state, and spawns Python background pipeline jobs.
- SQLite stores persistent projects, job stages, progress, errors, and events.
- Project files are managed under `.kitsmith/projects/<project-id>`.
- Heavy audio work runs off the UI thread in a cancellable background job.

The repository still contains a FastAPI app module, but the launch scripts use the Node bridge because Python HTTP servers on this inspected Windows host sent headers but stalled response bodies. The Node bridge was verified with live upload, polling, and ZIP download.

## Contracts

- `packages/contracts` mirrors the worker JSON contract for TypeScript.
- The API version is `2026-06-kitsmith-v1`.

## Provider Model

Separation providers implement a stable interface. The default `dsp-lite` provider performs deterministic local DSP and can run without model downloads. An external ML provider slot is present for user-approved RoFormer/audio-separator-style models.

## Persistence

Each project contains:

- `original/` read-only uploaded input.
- `working/` canonical float WAV.
- `assets/` stems, one-shots, loops, MIDI, recreated sounds.
- `exports/` report folder and ZIP.
- `manifest.json` as the project-level artifact index.
