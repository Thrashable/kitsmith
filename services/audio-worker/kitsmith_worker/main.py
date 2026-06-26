from __future__ import annotations

import asyncio
import json
import shutil
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from uuid import uuid4

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, StreamingResponse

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
from .schemas import CreateProjectSettings, ProjectDetail, ProjectSummary
from .utils import AUDIO_EXTENSIONS, file_sha256, parse_audio_info, safe_relative_path, sanitize_filename, utc_now


@asynccontextmanager
async def lifespan(_: FastAPI):
    ensure_app_dirs()
    init_db()
    yield


app = FastAPI(title="KitSmith Audio Worker", version=__version__, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "tauri://localhost"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_tasks: dict[str, asyncio.Task[Any]] = {}


def _summary_from_record(record: dict[str, Any]) -> ProjectSummary:
    audio_info = json.loads(record["audio_info_json"]) if record.get("audio_info_json") else None
    return ProjectSummary(
        id=record["id"],
        name=record["name"],
        status=record["status"],
        stage=record["stage"],
        progress=float(record["progress"]),
        createdAt=record["created_at"],
        updatedAt=record["updated_at"],
        audioInfo=audio_info,
        error=record.get("error"),
    )


def _detail_from_record(record: dict[str, Any]) -> ProjectDetail:
    summary = _summary_from_record(record)
    settings = CreateProjectSettings(**json.loads(record["settings_json"]))
    manifest = load_manifest(record) or {}
    export_zip = record.get("export_zip_path") or manifest.get("exportZipPath")
    if export_zip:
        try:
            relative_export = Path(export_zip).resolve().relative_to(Path(record["project_dir"]).resolve()).as_posix()
            export_zip = f"/projects/{record['id']}/files/{relative_export}?download=1"
        except Exception:
            pass
    return ProjectDetail(
        **summary.model_dump(),
        settings=settings,
        jobEvents=[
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
        analysis=manifest.get("analysis"),
        waveforms=manifest.get("waveforms"),
        assets=manifest.get("assets", []),
        recipes=manifest.get("recipes", []),
        sampleMatches=manifest.get("sampleMatches", []),
        exportZipPath=export_zip,
    )


@app.get("/health")
async def health() -> PlainTextResponse:
    return PlainTextResponse(f"ok {API_VERSION} {__version__}")


@app.get("/diagnostics")
async def diagnostics() -> Any:
    return collect_diagnostics()


@app.get("/projects")
async def projects() -> list[ProjectSummary]:
    return [_summary_from_record(record) for record in list_projects()]


@app.post("/projects")
async def create_project(settings: str = Form(...), file: UploadFile = File(...), autostart: bool = Form(True)) -> ProjectDetail:
    try:
        parsed_settings = CreateProjectSettings(**json.loads(settings))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid settings: {exc}") from exc
    if not parsed_settings.rightsAccepted:
        raise HTTPException(status_code=400, detail="Rights acknowledgement is required before processing.")
    extension = Path(file.filename or "").suffix.lower()
    if extension not in AUDIO_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported audio extension: {extension or 'none'}")
    project_id = str(uuid4())
    safe_name = sanitize_filename(parsed_settings.projectName)
    project_dir = PROJECTS_DIR / project_id
    originals = project_dir / "original"
    originals.mkdir(parents=True, exist_ok=True)
    source_path = originals / f"original{extension}"
    with source_path.open("wb") as handle:
        shutil.copyfileobj(file.file, handle)
    source_path.chmod(0o444)
    try:
        content_hash = file_sha256(source_path)
        audio_info = parse_audio_info(source_path, content_hash)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    create_project_record(project_id, safe_name, parsed_settings.model_dump(), project_dir, source_path, audio_info)
    if autostart:
        await start_project(project_id)
    record = get_project(project_id)
    if not record:
        raise HTTPException(status_code=500, detail="Project was not created.")
    return _detail_from_record(record)


@app.get("/projects/{project_id}")
async def read_project(project_id: str) -> ProjectDetail:
    record = get_project(project_id)
    if not record:
        raise HTTPException(status_code=404, detail="Project not found.")
    return _detail_from_record(record)


@app.post("/projects/{project_id}/start")
async def start_project(project_id: str) -> dict[str, str]:
    record = get_project(project_id)
    if not record:
        raise HTTPException(status_code=404, detail="Project not found.")
    existing = _tasks.get(project_id)
    if existing and not existing.done():
        return {"status": "already_running"}
    update_project(project_id, status="queued", stage="Queued", progress=0, cancel_requested=0, error=None)
    _tasks[project_id] = asyncio.create_task(asyncio.to_thread(run_pipeline, project_id))
    return {"status": "started"}


@app.post("/projects/{project_id}/cancel")
async def cancel_project(project_id: str) -> dict[str, str]:
    if not get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found.")
    request_cancel(project_id)
    return {"status": "cancel_requested"}


@app.post("/projects/{project_id}/export")
async def export_project(project_id: str) -> ProjectDetail:
    record = get_project(project_id)
    if not record:
        raise HTTPException(status_code=404, detail="Project not found.")
    if record["status"] != "completed":
        raise HTTPException(status_code=409, detail="Project must complete before export is available.")
    return _detail_from_record(record)


@app.get("/projects/{project_id}/events")
async def project_events(project_id: str) -> StreamingResponse:
    async def stream() -> Any:
        last_count = -1
        while True:
            record = get_project(project_id)
            if not record:
                yield "event: error\ndata: Project not found\n\n"
                return
            events = get_events(project_id)
            if len(events) != last_count:
                yield f"data: {json.dumps(events[-1] if events else {})}\n\n"
                last_count = len(events)
            if record["status"] in {"completed", "failed", "cancelled"}:
                return
            await asyncio.sleep(0.5)

    return StreamingResponse(stream(), media_type="text/event-stream")


@app.get("/projects/{project_id}/manifest")
async def project_manifest(project_id: str) -> Any:
    record = get_project(project_id)
    if not record:
        raise HTTPException(status_code=404, detail="Project not found.")
    return load_manifest(record) or {}


@app.get("/projects/{project_id}/files/{relative_path:path}")
async def project_file(project_id: str, relative_path: str, download: bool = False) -> FileResponse:
    record = get_project(project_id)
    if not record:
        raise HTTPException(status_code=404, detail="Project not found.")
    try:
        path = safe_relative_path(Path(record["project_dir"]), relative_path)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="File not found.")
    return FileResponse(path, filename=path.name if download else None)


def run() -> None:
    uvicorn.run("kitsmith_worker.main:app", host=API_HOST, port=API_PORT, reload=False, http="h11")


if __name__ == "__main__":
    run()
