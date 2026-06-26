from __future__ import annotations

import json
import shutil
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

from .analysis import analyze_project
from .audio_io import decode_to_working, waveform_peaks
from .database import add_event, get_project, is_cancel_requested, reset_cancel, update_project
from .exporter import build_export
from .midi import write_drum_midi, write_melodic_midi
from .providers import DspLiteProvider
from .schemas import AssetSummary, CreateProjectSettings
from .sample_index import match_samples
from .slicing import create_loops, extract_bass_one_shots, extract_drum_one_shots
from .recreation import create_recreations
from .utils import current_memory_mb, json_dump, json_load, nvidia_vram_mb, utc_now


class PipelineCancelled(Exception):
    pass


class PipelineContext:
    def __init__(self, project_id: str, project: dict[str, Any]) -> None:
        self.project_id = project_id
        self.project = project
        self.project_dir = Path(project["project_dir"])
        self.started = time.monotonic()
        self.log: list[str] = []
        self.device = "cpu"
        self.active_model = "none"

    def cancel_requested(self) -> bool:
        return is_cancel_requested(self.project_id)

    def emit(self, stage: str, progress: float, message: str, status: str = "running") -> None:
        if self.cancel_requested() and status == "running":
            raise PipelineCancelled("Processing was cancelled.")
        elapsed = time.monotonic() - self.started
        self.log.append(f"{utc_now()} [{stage}] {message}")
        update_project(
            self.project_id,
            status=status,
            stage=stage,
            progress=max(0.0, min(float(progress), 1.0)),
            error=None if status != "failed" else message,
        )
        add_event(
            self.project_id,
            status=status,
            stage=stage,
            progress=max(0.0, min(float(progress), 1.0)),
            message=message,
            elapsed_seconds=elapsed,
            device=self.device,
            active_model=self.active_model,
            vram_mb=nvidia_vram_mb(),
            ram_mb=current_memory_mb(),
        )


def _asset_url(project_id: str, asset: AssetSummary) -> AssetSummary:
    data = asset.model_dump()
    data["previewUrl"] = f"/projects/{project_id}/files/{asset.relativePath}"
    data["downloadUrl"] = f"/projects/{project_id}/files/{asset.relativePath}?download=1"
    return AssetSummary(**data)


def _stem_assets(project_dir: Path, project_id: str, stem_paths: dict[str, Path], confidence: dict[str, float]) -> list[AssetSummary]:
    assets: list[AssetSummary] = []
    for name, path in stem_paths.items():
        assets.append(
            _asset_url(
                project_id,
                AssetSummary(
                    id=str(uuid4()),
                    kind="stem",
                    label="extracted",
                    category=name,
                    name=path.name,
                    relativePath=path.resolve().relative_to(project_dir.resolve()).as_posix(),
                    sourceStem=name,
                    sourceTime=0.0,
                    confidence=round(confidence.get(name, 0.4), 3),
                    metadata={
                        "qualityNote": "Approximate DSP stem; use confidence and A/B checks.",
                        "vocalExcludedByDefault": name != "vocals",
                    },
                ),
            )
        )
    return assets


def _with_urls(project_id: str, assets: list[AssetSummary]) -> list[AssetSummary]:
    return [_asset_url(project_id, asset) for asset in assets]


def run_pipeline(project_id: str) -> None:
    project = get_project(project_id)
    if not project:
        return
    ctx = PipelineContext(project_id, project)
    reset_cancel(project_id)
    try:
        settings = CreateProjectSettings(**json.loads(project["settings_json"]))
        audio_info = json.loads(project["audio_info_json"])
        source_path = Path(project["source_path"])
        working_dir = ctx.project_dir / "working"
        stems_dir = ctx.project_dir / "assets" / "01_Stems"
        working_dir.mkdir(parents=True, exist_ok=True)
        ctx.emit("Validate and decode", 0.04, "Validated ffprobe metadata and project storage")
        working_wav = working_dir / "canonical_float32.wav"
        decode_to_working(source_path, working_wav, settings.outputSampleRate, type("AudioInfoObj", (), audio_info))
        ctx.emit("Normalize internal format", 0.16, "Decoded to stereo floating-point WAV")
        provider = DspLiteProvider()
        ctx.device = provider.device
        ctx.active_model = "kitsmith-dsp-lite-2026-06"
        result = provider.separate(
            working_wav,
            stems_dir,
            settings.qualityPreset,
            lambda stage, progress, message: ctx.emit(stage, progress, message),
            ctx.cancel_requested,
        )
        ctx.device = result.device
        ctx.active_model = result.model_id
        stem_assets = _stem_assets(ctx.project_dir, project_id, result.stem_paths, result.stem_confidence)
        ctx.emit("Analyze tempo/key/beats/sections", 0.55, "Estimating tempo, key, beat grid, and sections")
        analysis, beat_payload = analyze_project(
            result.instrumental_path,
            result.stem_paths["drums"],
            result.residual_db,
            result.warnings,
        )
        ctx.emit("Detect and classify sounds", 0.66, "Extracting drum and bass one-shots")
        drum_assets = extract_drum_one_shots(ctx.project_dir, result.stem_paths["drums"])
        bass_assets = extract_bass_one_shots(ctx.project_dir, result.stem_paths["bass"])
        one_shots = _with_urls(project_id, drum_assets + bass_assets)
        ctx.emit("Slice one-shots and loops", 0.74, "Creating beat-aligned loop candidates")
        loops = _with_urls(
            project_id,
            create_loops(ctx.project_dir, result.stem_paths, beat_payload, analysis.bpm, analysis.key),
        )
        ctx.emit("Transcribe MIDI", 0.81, "Writing confidence-aware MIDI estimates")
        midi_assets: list[AssetSummary] = []
        drum_midi = write_drum_midi(ctx.project_dir, drum_assets, analysis.bpm)
        if drum_midi:
            midi_assets.append(drum_midi)
        bass_midi = write_melodic_midi(ctx.project_dir, result.stem_paths["bass"], "bass", analysis.bpm, "A0", "C4")
        if bass_midi:
            midi_assets.append(bass_midi)
        melody_midi = write_melodic_midi(ctx.project_dir, result.instrumental_path, "melody", analysis.bpm, "C2", "C6")
        if melody_midi:
            midi_assets.append(melody_midi)
        midi_assets = _with_urls(project_id, midi_assets)
        ctx.emit("Create recreation guidance", 0.87, "Generating deterministic recipes and recreated variants")
        recipes, recreated = create_recreations(ctx.project_dir, one_shots, analysis.sampleRate)
        recreated = _with_urls(project_id, recreated)
        recreated_by_id = {asset.id: asset for asset in recreated}
        for recipe in recipes:
            recipe.variants = [recreated_by_id.get(variant.id, variant) for variant in recipe.variants]
        all_assets = stem_assets + one_shots + loops + midi_assets + recreated
        ctx.emit("Create recreation guidance", 0.9, "Matching optional local sample library")
        matches = match_samples(ctx.project_dir, all_assets, settings.sampleLibraryPath)
        waveforms = {
            "original": waveform_peaks(working_wav),
            "stems": {name: waveform_peaks(path) for name, path in result.stem_paths.items()},
        }
        provider_payload = {
            "providerId": result.provider_id,
            "modelId": result.model_id,
            "device": result.device,
            "stemConfidence": result.stem_confidence,
        }
        manifest = {
            "projectId": project_id,
            "projectName": project["name"],
            "settings": settings.model_dump(),
            "audioInfo": audio_info,
            "analysis": analysis.model_dump(),
            "beatGrid": beat_payload,
            "provider": provider_payload,
            "assets": [asset.model_dump() for asset in all_assets],
            "recipes": [recipe.model_dump() for recipe in recipes],
            "sampleMatches": [match.model_dump() for match in matches],
            "waveforms": waveforms,
            "updatedAt": utc_now(),
        }
        json_dump(ctx.project_dir / "manifest.json", manifest)
        ctx.emit("Build report and export preview", 0.94, "Creating reports and ZIP export")
        export_root, zip_path = build_export(
            ctx.project_dir,
            project["name"],
            settings,
            analysis,
            all_assets,
            recipes,
            matches,
            provider_payload,
            ctx.log,
        )
        manifest["exportZipPath"] = str(zip_path)
        manifest["exportRoot"] = str(export_root)
        json_dump(ctx.project_dir / "manifest.json", manifest)
        update_project(project_id, export_zip_path=str(zip_path))
        ctx.emit("Completed", 1.0, "KitSmith sound kit is ready", status="completed")
    except PipelineCancelled as exc:
        update_project(project_id, status="cancelled", stage="Cancelled", progress=0, error=str(exc))
        add_event(project_id, "cancelled", "Cancelled", 0, str(exc), time.monotonic() - ctx.started, ctx.device, ctx.active_model, nvidia_vram_mb(), current_memory_mb())
    except InterruptedError as exc:
        update_project(project_id, status="cancelled", stage="Cancelled", progress=0, error=str(exc))
        add_event(project_id, "cancelled", "Cancelled", 0, str(exc), time.monotonic() - ctx.started, ctx.device, ctx.active_model, nvidia_vram_mb(), current_memory_mb())
    except Exception as exc:
        message = f"{type(exc).__name__}: {exc}"
        update_project(project_id, status="failed", stage="Failed", error=message)
        add_event(project_id, "failed", "Failed", 0, message, time.monotonic() - ctx.started, ctx.device, ctx.active_model, nvidia_vram_mb(), current_memory_mb())


def load_manifest(project: dict[str, Any]) -> dict[str, Any] | None:
    manifest_path = Path(project["project_dir"]) / "manifest.json"
    return json_load(manifest_path, default=None)
