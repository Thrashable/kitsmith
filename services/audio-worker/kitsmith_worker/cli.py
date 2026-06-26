from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from uuid import uuid4

from . import __version__
from .config import API_VERSION, PROJECTS_DIR, ensure_app_dirs
from .database import create_project_record, get_events, get_project, init_db, list_projects, request_cancel, update_project
from .diagnostics import collect_diagnostics
from .pipeline import load_manifest, run_pipeline
from .schemas import CreateProjectSettings
from .utils import AUDIO_EXTENSIONS, file_sha256, parse_audio_info, safe_relative_path, sanitize_filename


def setup() -> None:
    ensure_app_dirs()
    init_db()


def print_json(payload) -> None:
    sys.stdout.write(json.dumps(payload, separators=(",", ":")))


def summary(record: dict) -> dict:
    return {
        "id": record["id"],
        "name": record["name"],
        "status": record["status"],
        "stage": record["stage"],
        "progress": float(record["progress"]),
        "createdAt": record["created_at"],
        "updatedAt": record["updated_at"],
        "audioInfo": json.loads(record["audio_info_json"]) if record.get("audio_info_json") else None,
        "error": record.get("error"),
    }


def detail(record: dict) -> dict:
    manifest = load_manifest(record) or {}
    export_zip = record.get("export_zip_path") or manifest.get("exportZipPath")
    if export_zip:
        try:
            relative_export = Path(export_zip).resolve().relative_to(Path(record["project_dir"]).resolve()).as_posix()
            export_zip = f"/projects/{record['id']}/files/{relative_export}?download=1"
        except Exception:
            pass
    return {
        **summary(record),
        "settings": json.loads(record["settings_json"]),
        "jobEvents": [
            {
                "jobId": event["job_id"],
                "projectId": event["project_id"],
                "status": event["status"],
                "stage": event["stage"],
                "progress": event["progress"],
                "message": event["message"],
                "elapsedSeconds": event["elapsed_seconds"],
                "device": event["device"],
                "activeModel": event["active_model"],
                "vramMb": event["vram_mb"],
                "ramMb": event["ram_mb"],
                "createdAt": event["created_at"],
            }
            for event in get_events(record["id"])
        ],
        "analysis": manifest.get("analysis"),
        "waveforms": manifest.get("waveforms"),
        "assets": manifest.get("assets", []),
        "recipes": manifest.get("recipes", []),
        "sampleMatches": manifest.get("sampleMatches", []),
        "exportZipPath": export_zip,
    }


def create_project(input_path: Path, settings_json: str) -> dict:
    settings = CreateProjectSettings(**json.loads(settings_json))
    if not settings.rightsAccepted:
        raise SystemExit("Rights acknowledgement is required before processing.")
    extension = input_path.suffix.lower()
    if extension not in AUDIO_EXTENSIONS:
        raise SystemExit(f"Unsupported audio extension: {extension or 'none'}")
    project_id = str(uuid4())
    safe_name = sanitize_filename(settings.projectName)
    project_dir = PROJECTS_DIR / project_id
    originals = project_dir / "original"
    originals.mkdir(parents=True, exist_ok=True)
    source_path = originals / f"original{extension}"
    shutil.copy2(input_path, source_path)
    source_path.chmod(0o444)
    audio_info = parse_audio_info(source_path, file_sha256(source_path))
    create_project_record(project_id, safe_name, settings.model_dump(), project_dir, source_path, audio_info)
    return detail(get_project(project_id))


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("health")
    sub.add_parser("diagnostics")
    sub.add_parser("list")
    detail_parser = sub.add_parser("detail")
    detail_parser.add_argument("project_id")
    manifest_parser = sub.add_parser("manifest")
    manifest_parser.add_argument("project_id")
    create_parser = sub.add_parser("create")
    create_parser.add_argument("--input", required=True)
    create_parser.add_argument("--settings-json", required=True)
    run_parser = sub.add_parser("run")
    run_parser.add_argument("project_id")
    start_parser = sub.add_parser("start")
    start_parser.add_argument("project_id")
    cancel_parser = sub.add_parser("cancel")
    cancel_parser.add_argument("project_id")
    file_parser = sub.add_parser("file-path")
    file_parser.add_argument("project_id")
    file_parser.add_argument("relative_path")
    args = parser.parse_args()
    setup()
    if args.cmd == "health":
        print_json({"status": "ok", "apiVersion": API_VERSION, "workerVersion": __version__})
    elif args.cmd == "diagnostics":
        print_json(collect_diagnostics().model_dump())
    elif args.cmd == "list":
        print_json([summary(record) for record in list_projects()])
    elif args.cmd == "detail":
        record = get_project(args.project_id)
        if not record:
            raise SystemExit("Project not found.")
        print_json(detail(record))
    elif args.cmd == "manifest":
        record = get_project(args.project_id)
        if not record:
            raise SystemExit("Project not found.")
        print_json(load_manifest(record) or {})
    elif args.cmd == "create":
        print_json(create_project(Path(args.input), args.settings_json))
    elif args.cmd == "run":
        run_pipeline(args.project_id)
    elif args.cmd == "start":
        update_project(args.project_id, status="queued", stage="Queued", progress=0, cancel_requested=0, error=None)
        print_json({"status": "queued"})
    elif args.cmd == "cancel":
        request_cancel(args.project_id)
        print_json({"status": "cancel_requested"})
    elif args.cmd == "file-path":
        record = get_project(args.project_id)
        if not record:
            raise SystemExit("Project not found.")
        path = safe_relative_path(Path(record["project_dir"]), args.relative_path)
        if not path.exists() or not path.is_file():
            raise SystemExit("File not found.")
        sys.stdout.write(str(path))


if __name__ == "__main__":
    main()
