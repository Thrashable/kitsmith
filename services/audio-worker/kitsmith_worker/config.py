from __future__ import annotations

import os
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
WORKER_ROOT = Path(__file__).resolve().parents[1]
APP_HOME = Path(os.environ.get("KITSMITH_HOME", REPO_ROOT / ".kitsmith")).resolve()
PROJECTS_DIR = APP_HOME / "projects"
MODEL_CACHE_DIR = APP_HOME / "models"
SAMPLE_INDEX_DIR = APP_HOME / "sample_index"
DB_PATH = APP_HOME / "kitsmith.sqlite3"
API_HOST = os.environ.get("KITSMITH_WORKER_HOST", "127.0.0.1")
API_PORT = int(os.environ.get("KITSMITH_WORKER_PORT", "8766"))
PIPELINE_VERSION = "2026-06-dsp-v1"
API_VERSION = "2026-06-kitsmith-v1"


def ensure_app_dirs() -> None:
    for path in (APP_HOME, PROJECTS_DIR, MODEL_CACHE_DIR, SAMPLE_INDEX_DIR):
        path.mkdir(parents=True, exist_ok=True)
