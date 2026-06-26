from __future__ import annotations

import json
import shutil
import uuid
import zipfile
from pathlib import Path

from kitsmith_worker.database import create_project_record, get_project, init_db
from kitsmith_worker.pipeline import run_pipeline
from kitsmith_worker.schemas import CreateProjectSettings
from kitsmith_worker.synthetic import generate_synthetic_song
from kitsmith_worker.utils import file_sha256, parse_audio_info, safe_relative_path, sanitize_filename


def test_sanitize_and_safe_relative(tmp_path: Path) -> None:
    assert sanitize_filename("bad<>name?.wav") == "bad_name_.wav"
    inside = safe_relative_path(tmp_path, "a/b.wav")
    assert inside == tmp_path / "a" / "b.wav"


def test_synthetic_fixture_and_full_pipeline(tmp_path: Path) -> None:
    init_db()
    source = tmp_path / "synthetic.wav"
    generate_synthetic_song(source, bars=4)
    assert source.exists()
    audio_info = parse_audio_info(source, file_sha256(source))
    assert audio_info["duration"] > 7
    project_id = str(uuid.uuid4())
    project_dir = tmp_path / "project"
    original_dir = project_dir / "original"
    original_dir.mkdir(parents=True)
    managed_source = original_dir / "original.wav"
    shutil.copy2(source, managed_source)
    settings = CreateProjectSettings(
        projectName="Synthetic Test",
        qualityPreset="fast",
        outputSampleRate="source",
        includeHiddenVocalStem=False,
        exportVocalStem=False,
        rightsAccepted=True,
    )
    create_project_record(project_id, "Synthetic Test", settings.model_dump(), project_dir, managed_source, audio_info)
    run_pipeline(project_id)
    project = get_project(project_id)
    assert project is not None
    assert project["status"] == "completed", project.get("error")
    manifest = json.loads((project_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["analysis"]["bpm"] > 0
    assert any(asset["kind"] == "stem" and asset["category"] == "instrumental" for asset in manifest["assets"])
    assert any(asset["kind"] == "one_shot" for asset in manifest["assets"])
    assert any(asset["kind"] == "midi" for asset in manifest["assets"])
    assert any(asset["kind"] == "recreated" for asset in manifest["assets"])
    zip_path = Path(project["export_zip_path"])
    assert zip_path.exists()
    with zipfile.ZipFile(zip_path) as archive:
        names = set(archive.namelist())
    assert any(name.endswith("08_Reports/manifest.json") for name in names)
    assert any(name.endswith("01_Stems/instrumental.wav") for name in names)
    assert not any("Optional_Vocals" in name for name in names)

