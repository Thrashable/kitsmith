# KitSmith — Portfolio Polish Changelog

**Date:** 2026-06-25

## Original baseline
- Source: `C:\Users\kelle\Desktop\codextest\questions\KitSmith` (preserved, untouched).
- Tauri + React + Node-bridge + Python-worker desktop app. Strong existing docs (ARCHITECTURE, AUDIO_PIPELINE, MODELS_AND_LICENSES, PRIVACY_AND_RIGHTS, TROUBLESHOOTING_WINDOWS). README honest and current. **Real MSI + NSIS installers present on disk** (verified this pass).

## Working copy created
- Clean **source** copy at `C:\Users\kelle\newClaude\portfolio-ready\kitsmith` — 112 files, 5 MB. Excluded `node_modules`, `.venv*`, Rust `target/`, `dist`, `output`, `.kitsmith`, `.git`, and all `*.exe`/`*.msi` build outputs. This is a clean source repo; the installers are referenced by checksum (the owner attaches them to a GitHub Release).

## Delivery decision
- KitSmith is a **desktop app** and cannot become a hosted website without removing its purpose. Per the desktop-delivery path, the recruiter deliverable is a **landing page + installer + checksums + docs**, not a web conversion.

## Files changed / added (in the copy only)
- **Added** `landing/index.html` — a recruiter-facing landing page: what it does, verified feature list, **download section with both installers + real SHA-256 checksums + verify command**, OS requirements, "how it's built", privacy, honest status/limitations. Its own studio visual identity (distinct from the other projects).
- **Added** `PORTFOLIO_CASE_STUDY.md`, `PORTFOLIO_CHANGELOG.md`, `docs/SCREENSHOTS.md`.
- `README.md` — enhanced with recruiter framing, my-role, landing-page link, installer checksums, and a STAR summary (technical content preserved).

## Computed installer checksums (SHA-256)
- `KitSmith_0.1.0_x64_en-US.msi` (2.82 MB): `0F69FBC8A0A23F036E5E6C4D6BCCA92ACFABA39DFA3A767DAEEB45509DD59E66`
- `KitSmith_0.1.0_x64-setup.exe` (1.87 MB): `B34E8A81F93588616DB6AE919E4029B0082F42D4F1C2156DE640F51F4CF7D2B3`

## Security changes
- No secrets found (no `.env`, no API keys — local-first app). Clean source copy excludes all binaries and build artifacts. PII: none.

## Tests performed (this pass)
- Confirmed both installers exist on disk; computed and published their SHA-256 checksums.
- Built + served the landing page; HTTP-verified it returns 200 with the correct title, both checksums, and the honest-scope section; confirmed zero `<script>` tags (static, no runtime risk) and no stray characters.
- **Not performed:** rebuilding/running the desktop app (requires Rust/Python/FFmpeg/VS Build Tools). The app's functionality rests on the project's own verified test log (2026-06-19: `test_all.ps1` + `build_windows.ps1`) and code review — not re-verified here.

## Remaining limitations
- UI screenshots/recording not yet captured (`docs/SCREENSHOTS.md`).
- Installer download links on the landing page are placeholders until the owner publishes a GitHub Release.
- Desktop app not rebuilt this pass.
