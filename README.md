# KitSmith

> A local-first Windows desktop app that turns audio **you own** into a vocal-free producer **sound kit** — stems, one-shots, MIDI, and analysis — fully offline, nothing uploaded. Ships as native MSI + NSIS installers.

**One-sentence description:** KitSmith runs a Python audio worker behind a local Node HTTP bridge, wrapped in a React/Tauri desktop UI, to convert authorized audio into an exportable producer kit on your machine.

**🔗 Live landing & download page:** https://kitsmith-portfolio-kp.netlify.app — what it does, installer downloads with SHA-256 checksums, and how it's built. *(This is a desktop app; the page is the recruiter overview + download hub.)*

## My role
Solo, self-directed project built with AI-assisted development (Codex). I designed the three-process architecture (Tauri UI ⟷ Node bridge ⟷ Python worker), implemented the DSP/analysis/slicing/MIDI/export pipeline, SQLite job state, a swappable provider abstraction for stem separation, the build/test scripts, and produced the native Windows installers.

## Quick Start (run from source — Windows)

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\run_dev.ps1
```

The run script builds the UI, serves it at `http://localhost:5173`, and connects it to the local worker bridge at `http://127.0.0.1:8766`. To open the compiled Windows desktop shell after `scripts\build_windows.ps1` produces `kitsmith.exe`:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_desktop.ps1
```

## Install the built app (no toolchain needed)
Windows 10/11 x64. The owner publishes these on a GitHub Release; **verify the checksum** before installing:

| Installer | Size | SHA-256 |
|---|---|---|
| `KitSmith_0.1.0_x64_en-US.msi` | 2.82 MB | `0F69FBC8A0A23F036E5E6C4D6BCCA92ACFABA39DFA3A767DAEEB45509DD59E66` |
| `KitSmith_0.1.0_x64-setup.exe` | 1.87 MB | `B34E8A81F93588616DB6AE919E4029B0082F42D4F1C2156DE640F51F4CF7D2B3` |

```powershell
Get-FileHash .\KitSmith_0.1.0_x64_en-US.msi -Algorithm SHA256   # compare to the value above
```

## What Works Locally
- Upload WAV, FLAC, MP3, M4A/AAC, or OGG; validate with `ffprobe`; copy into an app-managed project.
- Persistent SQLite job with progress, cancellation, diagnostics, and recovery.
- Decode to canonical float WAV; create vocal-excluded instrumental stems via the provider abstraction.
- Analyze BPM, key, beat grid, sections, waveform peaks, and confidence.
- Slice drum/bass/melody one-shots and loops; generate confidence-aware drum and melodic MIDI.
- Build deterministic recreation recipes + synthesized recreated WAV variants.
- Index an optional local sample folder and return closest matches **without copying** matched samples.
- Export the ZIP kit structure with Markdown/HTML reports and manifest metadata.

The always-available `dsp-lite` separation provider is deterministic and local. High-quality six-stem ML providers are represented in the model registry and are only installed/downloaded **after user approval** (not bundled).

## Technology stack
- **UI:** React 18, TypeScript, Vite, Tauri 2 (Rust shell)
- **Bridge:** Node HTTP server (Windows-reliable IPC to the worker)
- **Worker:** Python (librosa, scipy, numpy) — DSP, analysis, slicing, MIDI, export
- **State:** SQLite (projects + jobs)
- **Build/test:** PowerShell scripts; Playwright smoke test; MSI + NSIS packaging

## Architecture overview
```
Tauri (Rust) shell → React/TS UI  <->  Node bridge (127.0.0.1:8766)  <->  Python audio worker
                                              |
                                            SQLite (project + job state)
```
See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and [`docs/AUDIO_PIPELINE.md`](docs/AUDIO_PIPELINE.md).

## Validation
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\test_all.ps1
```
Generates a synthetic non-copyright fixture, runs the Python pipeline tests, TypeScript checks, frontend tests, production build, and a Playwright smoke test that uploads the fixture and verifies the export tab. Verified locally on **2026-06-19** (full suite + `build_windows.ps1` producing both installers; dependency + npm audit 0 vulnerabilities).

## Environment variables
None required for the core local workflow. Optional ML providers are downloaded only with explicit user approval.

## Current status
**Feature-complete and build-verified** (2026-06-19), with shipped MSI/NSIS installers. Local `dsp-lite` separation works offline; ML separation is an opt-in provider slot.

## Known limitations
- Building from source needs Python, FFmpeg, Node, Rust/Cargo, and Visual Studio Build Tools 2022.
- High-quality ML stem separation is not bundled (provider slot, user-approved download).
- UI screenshots/recording still to be captured (see `docs/SCREENSHOTS.md`).

## Security & privacy notes
- **Local-first:** audio is processed on your machine and never uploaded. You confirm rights to the audio before processing.
- No secrets in the repo; no API keys required. See [`docs/PRIVACY_AND_RIGHTS.md`](docs/PRIVACY_AND_RIGHTS.md) and [`docs/MODELS_AND_LICENSES.md`](docs/MODELS_AND_LICENSES.md).

## Planned improvements
- Bundle an approved ML separator behind explicit consent; macOS/Linux packaging; landing-page screenshots + demo recording.

## STAR summary
- **Situation:** Producers want stems/loops/MIDI from reference audio they own, but cloud tools require uploading copyrighted audio and don't run offline.
- **Task:** Build a local Windows desktop app that turns authorized audio into a usable sound kit, end to end.
- **Action:** Built a Tauri + React UI, put a Node HTTP bridge between it and a Python DSP worker for Windows reliability, implemented separation/analysis/slicing/MIDI/export with SQLite job state and a swappable provider abstraction, added a Playwright smoke test, and packaged MSI/NSIS installers.
- **Result:** A feature-complete app with working Windows installers; the full upload→export pipeline runs locally and was verified on 2026-06-19. Lesson: when one runtime fights the platform, a thin bridge process beats forcing direct integration.

## Docs
- [Architecture](docs/ARCHITECTURE.md) · [Audio pipeline](docs/AUDIO_PIPELINE.md) · [Models & licenses](docs/MODELS_AND_LICENSES.md) · [Privacy & rights](docs/PRIVACY_AND_RIGHTS.md) · [Windows troubleshooting](docs/TROUBLESHOOTING_WINDOWS.md)
