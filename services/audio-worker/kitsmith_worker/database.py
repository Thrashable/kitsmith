from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any

from .config import DB_PATH, ensure_app_dirs
from .utils import utc_now


_LOCAL = threading.local()


def connect() -> sqlite3.Connection:
    ensure_app_dirs()
    connection = getattr(_LOCAL, "connection", None)
    if connection is None:
        connection = sqlite3.connect(DB_PATH, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")
        _LOCAL.connection = connection
    return connection


def init_db() -> None:
    db = connect()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS projects (
          id TEXT PRIMARY KEY,
          name TEXT NOT NULL,
          status TEXT NOT NULL,
          stage TEXT NOT NULL,
          progress REAL NOT NULL DEFAULT 0,
          settings_json TEXT NOT NULL,
          audio_info_json TEXT,
          source_path TEXT,
          project_dir TEXT NOT NULL,
          error TEXT,
          export_zip_path TEXT,
          cancel_requested INTEGER NOT NULL DEFAULT 0,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS events (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          job_id TEXT NOT NULL,
          project_id TEXT NOT NULL,
          status TEXT NOT NULL,
          stage TEXT NOT NULL,
          progress REAL NOT NULL,
          message TEXT NOT NULL,
          elapsed_seconds REAL NOT NULL,
          device TEXT NOT NULL,
          active_model TEXT NOT NULL,
          vram_mb INTEGER,
          ram_mb INTEGER,
          created_at TEXT NOT NULL,
          FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
        );
        """
    )
    db.commit()


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)


def create_project_record(
    project_id: str,
    name: str,
    settings: dict[str, Any],
    project_dir: Path,
    source_path: Path,
    audio_info: dict[str, Any],
) -> None:
    now = utc_now()
    db = connect()
    db.execute(
        """
        INSERT INTO projects (
          id, name, status, stage, progress, settings_json, audio_info_json,
          source_path, project_dir, created_at, updated_at
        ) VALUES (?, ?, 'created', 'Ready', 0, ?, ?, ?, ?, ?, ?)
        """,
        (
            project_id,
            name,
            json.dumps(settings),
            json.dumps(audio_info),
            str(source_path),
            str(project_dir),
            now,
            now,
        ),
    )
    db.commit()


def list_projects() -> list[dict[str, Any]]:
    rows = connect().execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
    return [dict(row) for row in rows]


def get_project(project_id: str) -> dict[str, Any] | None:
    row = connect().execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    return row_to_dict(row)


def update_project(project_id: str, **fields: Any) -> None:
    if not fields:
        return
    fields["updated_at"] = utc_now()
    assignments = ", ".join(f"{key} = ?" for key in fields)
    values = list(fields.values())
    values.append(project_id)
    db = connect()
    db.execute(f"UPDATE projects SET {assignments} WHERE id = ?", values)
    db.commit()


def request_cancel(project_id: str) -> None:
    update_project(project_id, cancel_requested=1)


def is_cancel_requested(project_id: str) -> bool:
    row = connect().execute("SELECT cancel_requested FROM projects WHERE id = ?", (project_id,)).fetchone()
    return bool(row and row["cancel_requested"])


def add_event(
    project_id: str,
    status: str,
    stage: str,
    progress: float,
    message: str,
    elapsed_seconds: float,
    device: str,
    active_model: str,
    vram_mb: int | None,
    ram_mb: int | None,
) -> None:
    now = utc_now()
    db = connect()
    db.execute(
        """
        INSERT INTO events (
          job_id, project_id, status, stage, progress, message, elapsed_seconds,
          device, active_model, vram_mb, ram_mb, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            project_id,
            project_id,
            status,
            stage,
            float(progress),
            message,
            float(elapsed_seconds),
            device,
            active_model,
            vram_mb,
            ram_mb,
            now,
        ),
    )
    db.commit()


def get_events(project_id: str, limit: int = 500) -> list[dict[str, Any]]:
    rows = connect().execute(
        "SELECT * FROM events WHERE project_id = ? ORDER BY id DESC LIMIT ?",
        (project_id, limit),
    ).fetchall()
    return [dict(row) for row in reversed(rows)]


def reset_cancel(project_id: str) -> None:
    update_project(project_id, cancel_requested=0)

