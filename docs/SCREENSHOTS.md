# Screenshots to capture

KitSmith is a desktop app; these screenshots make the landing page and case study tangible. Save them in `docs/` and reference them from `landing/index.html`.

Run the app first (Windows, full toolchain):
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\run_dev.ps1   # UI at http://localhost:5173
# or the compiled shell after scripts\build_windows.ps1:
powershell -ExecutionPolicy Bypass -File .\scripts\run_desktop.ps1
```

| File | What to capture |
|---|---|
| `screenshot-upload.png` | The upload / new-project screen |
| `screenshot-analysis.png` | Analysis results (BPM, key, sections, waveform) |
| `screenshot-export.png` | The export tab + resulting ZIP kit structure |
| `screenshot-app.png` | The desktop window (Tauri shell) for the landing hero |
| `demo.mp4` / `demo.gif` | A 30–60s screen recording of upload → analyze → export |

> The Playwright smoke test (`tests/`) already drives upload → export; it's the easiest way to reach a good screenshot state.
