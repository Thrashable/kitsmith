# KitSmith — Case Study

## Overview
KitSmith is a local-first **Windows desktop app** that turns audio you own into a vocal-free producer "sound kit" — instrumental stems, sliced one-shots, MIDI, and full analysis (BPM/key/sections) — exported as a ZIP. Everything runs offline; nothing is uploaded. It ships as real **MSI and NSIS installers**.

## Problem
Producers want stems, loops, and MIDI from reference audio they have the rights to. Cloud tools require uploading copyrighted audio and don't run offline, and rolling your own means stitching DSP, a UI, and packaging together reliably on Windows.

## Solution
A single desktop app that runs the whole pipeline locally: import → validate → separate stems → analyze → slice → generate MIDI → export a ZIP kit with reports, backed by persistent SQLite job state with progress, cancellation, and recovery.

## Intended user
Music producers / beatmakers who want a private, offline way to derive kits from audio they own.

## My role
Solo, self-directed project built with AI-assisted development (Codex). I designed the three-process architecture, implemented the Python DSP/analysis/slicing/MIDI/export pipeline, the Node bridge, the React/Tauri UI wiring, SQLite job state, the provider abstraction, the build/test scripts, and produced the native installers. In the portfolio pass I created a **recruiter landing page** (with verified installer checksums) and honest docs.

## Key features
- Import WAV/FLAC/MP3/M4A/OGG; validate with `ffprobe`.
- Local `dsp-lite` stem separation (deterministic, offline).
- BPM/key/beat-grid/sections/waveform analysis with confidence.
- Drum/bass/melody one-shot + loop slicing; confidence-aware drum + melodic MIDI.
- Optional local sample-folder matching (no copying of matched samples).
- ZIP export with Markdown/HTML reports + manifest; SQLite job progress/cancel/recovery.
- Native MSI + NSIS Windows installers.

## Technical approach
- **Tauri 2 (Rust shell) + React/TypeScript/Vite** desktop UI.
- A **Node HTTP bridge** sits between the UI and a **Python worker** (librosa/scipy/numpy) — the key decision that made Python's DSP talk reliably to the desktop shell on Windows.
- **SQLite** for project/job persistence; a **provider abstraction** so stem-separation backends (local `dsp-lite` now; ML providers later) are swappable.
- **Playwright** smoke test drives the real UI end-to-end (upload fixture → verify export tab).

## Architecture
```
Tauri (Rust) desktop shell
   React/TS UI  <->  Node HTTP bridge (127.0.0.1:8766)  <->  Python audio worker
                                   |
                                 SQLite (project + job state)
   build: scripts\build_windows.ps1 → MSI + NSIS installers
```

## Challenges
- **Windows reliability:** getting a Python DSP backend to communicate cleanly with the desktop shell was the core problem; a thin Node bridge proved more robust than forcing direct integration.
- **Honest capability scoping:** the local `dsp-lite` separator is deterministic but not commercial-grade; rather than overclaim, high-quality ML separators are a **provider slot** that only downloads after explicit user approval.
- **Shipping, not just running:** producing signed-shape MSI/NSIS installers (Rust + VS Build Tools) is a real packaging effort beyond "it runs on my machine."

## STAR story (≈60s spoken)
- **Situation:** As a producer I wanted stems, loops, and MIDI out of reference audio I own, but cloud tools mean uploading copyrighted audio and I wanted everything offline.
- **Task:** Build a local Windows desktop app that turns authorized audio into a usable sound kit, end to end.
- **Action:** I built the UI in Tauri + React, but Python did the DSP — and getting them to talk reliably on Windows was the hard part, so I put a small Node HTTP bridge between them. The Python worker separates stems, analyzes BPM/key/sections, slices one-shots, and generates MIDI, then exports a ZIP with reports. I kept job state in SQLite, abstracted separation behind a provider interface so an ML model can slot in with consent, added a Playwright smoke test, and packaged it into MSI/NSIS installers.
- **Result & current outcome:** A feature-complete app with working Windows installers — the full upload-to-export pipeline runs locally and was verified on 2026-06-19 (full test suite + build). The lesson was architectural: when one runtime fights the platform, a thin bridge process can be cleaner than forcing it.

## Verified outcome (this portfolio pass)
- ✅ Both installers confirmed present on disk; computed SHA-256 checksums and published them on the landing page.
- ✅ Clean source copy created (112 files, 5 MB — no build artifacts/secrets).
- ✅ Recruiter landing page built and verified serving (static, no JS).
- ℹ️ The app itself was **not rebuilt/run** in this pass (needs Rust/Python/FFmpeg/VS Build Tools); its functionality is per the project's own verified test log (2026-06-19) and code.

## Current limitations
- Building from source needs Python, FFmpeg, Node, Rust, and VS Build Tools 2022.
- High-quality ML stem separation is opt-in (provider slot), not bundled.
- UI screenshots/recording still to be captured (`docs/SCREENSHOTS.md`).

## Future improvements
- Bundle an approved ML separator behind explicit consent.
- macOS/Linux packaging.
- Screenshots + a short demo recording on the landing page.
