# Progress Log

## 2026-06-19

- Extracted and read the provided KitSmith package, including `START_HERE.txt` and `MASTER_CODEX_PROMPT.md`.
- Built the local-first monorepo with React/Vite desktop UI, Tauri shell files, Node worker bridge, Python audio worker, SQLite persistence, scripts, tests, and docs.
- Implemented the end-to-end local audio workflow: upload, rights acknowledgement, persistent project/job, decode, separation provider, analysis, slicing, MIDI, recreation recipes, sample matching, previews, reports, and ZIP export with vocals excluded by default.
- Verified the synthetic fixture pipeline, provider registry diagnostics, frontend tests, production build, and browser E2E workflow with `scripts\test_all.ps1`.
- Verified a live browser workflow that uploads the synthetic song, reaches completed results, and exposes the ZIP export.
- Installed PyTorch `2.11.0+cu128`; worker diagnostics now report CUDA active on the RTX 5080.
- Installed Rustup/Cargo and Visual Studio Build Tools 2022; generated MSI and NSIS Windows installer bundles.
- Upgraded JS dev tooling and confirmed `npm audit` reports 0 vulnerabilities.

## Honest Limitations

- Current active separation provider is `dsp-lite`, a deterministic DSP provider. High-quality six-stem ML model weights are not bundled or silently downloaded.
- The compiled Tauri desktop shell connects to the same local worker bridge; `scripts\run_desktop.ps1` starts the bridge and opens the desktop executable for review.
- Browser upload and microphone capture are implemented. WASAPI loopback capture remains a native-shell follow-up.
