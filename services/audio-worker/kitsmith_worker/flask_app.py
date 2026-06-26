from __future__ import annotations

import json
import shutil
import threading
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

from flask import Flask, Response, jsonify, request, send_file

from . import __version__
from .config import API_HOST, API_PORT, API_VERSION, PROJECTS_DIR, ensure_app_dirs
from .database import (
    create_project_record,
    get_events,
    get_project,
    init_db,
    list_projects,
    request_cancel,
    update_project,
)
from .diagnostics import collect_diagnostics
from .pipeline import load_manifest, run_pipeline
from .schemas import CreateProjectSettings
from .utils import AUDIO_EXTENSIONS, file_sha256, parse_audio_info, safe_relative_path, sanitize_filename


app = Flask(__name__)
_tasks: dict[str, threading.Thread] = {}


def setup() -> None:
    ensure_app_dirs()
    init_db()


@app.after_request
def add_cors(response: Response) -> Response:
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


@app.route("/", defaults={"path": ""}, methods=["OPTIONS"])
@app.route("/<path:path>", methods=["OPTIONS"])
def options(path: str) -> Response:
    return Response(status=204)


def summary_from_record(record: dict[str, Any]) -> dict[str, Any]:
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


def detail_from_record(record: dict[str, Any]) -> dict[str, Any]:
    manifest = load_manifest(record) or {}
    export_zip = record.get("export_zip_path") or manifest.get("exportZipPath")
    if export_zip:
        try:
            relative_export = Path(export_zip).resolve().relative_to(Path(record["project_dir"]).resolve()).as_posix()
            export_zip = f"/projects/{record['id']}/files/{relative_export}?download=1"
        except Exception:
            pass
    return {
        **summary_from_record(record),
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


@app.get("/health")
def health() -> Response:
    return Response(f"ok {API_VERSION} {__version__}", mimetype="text/plain")


@app.get("/diagnostics")
def diagnostics() -> Any:
    return jsonify(collect_diagnostics().model_dump())


@app.get("/projects")
def projects() -> Any:
    return jsonify([summary_from_record(record) for record in list_projects()])


@app.post("/projects")
def create_project() -> Any:
    try:
        parsed_settings = CreateProjectSettings(**json.loads(request.form["settings"]))
    except Exception as exc:
        return jsonify({"detail": f"Invalid settings: {exc}"}), 400
    if not parsed_settings.rightsAccepted:
        return jsonify({"detail": "Rights acknowledgement is required before processing."}), 400
    uploaded = request.files.get("file")
    if uploaded is None:
        return jsonify({"detail": "No audio file was uploaded."}), 400
    extension = Path(uploaded.filename or "").suffix.lower()
    if extension not in AUDIO_EXTENSIONS:
        return jsonify({"detail": f"Unsupported audio extension: {extension or 'none'}"}), 400
    project_id = str(uuid4())
    safe_name = sanitize_filename(parsed_settings.projectName)
    project_dir = PROJECTS_DIR / project_id
    originals = project_dir / "original"
    originals.mkdir(parents=True, exist_ok=True)
    source_path = originals / f"original{extension}"
    uploaded.save(source_path)
    source_path.chmod(0o444)
    try:
        content_hash = file_sha256(source_path)
        audio_info = parse_audio_info(source_path, content_hash)
    except Exception as exc:
        return jsonify({"detail": str(exc)}), 400
    create_project_record(project_id, safe_name, parsed_settings.model_dump(), project_dir, source_path, audio_info)
    if request.form.get("autostart", "true").lower() == "true":
        start_project(project_id)
    record = get_project(project_id)
    return jsonify(detail_from_record(record))


@app.get("/projects/<project_id>")
def read_project(project_id: str) -> Any:
    record = get_project(project_id)
    if not record:
        return jsonify({"detail": "Project not found."}), 404
    return jsonify(detail_from_record(record))


@app.post("/projects/<project_id>/start")
def start_project(project_id: str) -> Any:
    record = get_project(project_id)
    if not record:
        return jsonify({"detail": "Project not found."}), 404
    existing = _tasks.get(project_id)
    if existing and existing.is_alive():
        return jsonify({"status": "already_running"})
    update_project(project_id, status="queued", stage="Queued", progress=0, cancel_requested=0, error=None)
    thread = threading.Thread(target=run_pipeline, args=(project_id,), daemon=True)
    _tasks[project_id] = thread
    thread.start()
    return jsonify({"status": "started"})


@app.post("/projects/<project_id>/cancel")
def cancel_project(project_id: str) -> Any:
    if not get_project(project_id):
        return jsonify({"detail": "Project not found."}), 404
    request_cancel(project_id)
    return jsonify({"status": "cancel_requested"})


@app.post("/projects/<project_id>/export")
def export_project(project_id: str) -> Any:
    record = get_project(project_id)
    if not record:
        return jsonify({"detail": "Project not found."}), 404
    if record["status"] != "completed":
        return jsonify({"detail": "Project must complete before export is available."}), 409
    return jsonify(detail_from_record(record))


@app.get("/projects/<project_id>/events")
def events(project_id: str) -> Response:
    def stream():
        last_count = -1
        while True:
            record = get_project(project_id)
            if not record:
                yield "event: error\ndata: Project not found\n\n"
                return
            current = get_events(project_id)
            if len(current) != last_count:
                yield f"data: {json.dumps(current[-1] if current else {})}\n\n"
                last_count = len(current)
            if record["status"] in {"completed", "failed", "cancelled"}:
                return
            time.sleep(0.5)

    return Response(stream(), mimetype="text/event-stream")


@app.get("/projects/<project_id>/manifest")
def manifest(project_id: str) -> Any:
    record = get_project(project_id)
    if not record:
        return jsonify({"detail": "Project not found."}), 404
    return jsonify(load_manifest(record) or {})


@app.get("/projects/<project_id>/files/<path:relative_path>")
def project_file(project_id: str, relative_path: str) -> Any:
    record = get_project(project_id)
    if not record:
        return jsonify({"detail": "Project not found."}), 404
    try:
        path = safe_relative_path(Path(record["project_dir"]), relative_path)
    except RuntimeError as exc:
        return jsonify({"detail": str(exc)}), 400
    if not path.exists() or not path.is_file():
        return jsonify({"detail": "File not found."}), 404
    return send_file(path, as_attachment=request.args.get("download") == "1", download_name=path.name)


def run() -> None:
    setup()
    app.run(host=API_HOST, port=API_PORT, threaded=True, debug=False, use_reloader=False)


if __name__ == "__main__":
    run()
