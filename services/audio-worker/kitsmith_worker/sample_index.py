from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from .audio_io import asset_descriptor
from .schemas import AssetSummary, SampleMatch
from .utils import AUDIO_EXTENSIONS, file_sha256, json_dump, json_load


def _vector(descriptor: dict[str, Any]) -> np.ndarray:
    keys = ["duration", "rms", "centroid", "rolloff", "flatness", "zcr", "peak"]
    values = []
    for key in keys:
        value = float(descriptor.get(key, 0.0) or 0.0)
        if key in {"centroid", "rolloff"}:
            value /= 10000.0
        elif key == "duration":
            value = min(value, 8.0) / 8.0
        values.append(value)
    return np.array(values, dtype=np.float32)


def build_index(library_path: Path, index_path: Path, limit: int = 800) -> list[dict[str, Any]]:
    if not library_path.exists() or not library_path.is_dir():
        return []
    existing = json_load(index_path, default={}) or {}
    entries: list[dict[str, Any]] = []
    files = [p for p in library_path.rglob("*") if p.is_file() and p.suffix.lower() in AUDIO_EXTENSIONS]
    for path in files[:limit]:
        try:
            stat = path.stat()
            cache_key = f"{path}|{stat.st_mtime_ns}|{stat.st_size}"
            if cache_key in existing:
                entries.append(existing[cache_key])
                continue
            descriptor = asset_descriptor(path)
            entry = {
                "path": str(path),
                "hash": file_sha256(path),
                "descriptor": descriptor,
            }
            existing[cache_key] = entry
            entries.append(entry)
        except Exception:
            continue
    json_dump(index_path, existing)
    return entries


def match_samples(
    project_dir: Path,
    assets: list[AssetSummary],
    sample_library_path: str | None,
    max_matches_per_asset: int = 3,
) -> list[SampleMatch]:
    if not sample_library_path:
        return []
    library_path = Path(sample_library_path).expanduser().resolve()
    index_path = project_dir / "sample_library_index.json"
    entries = build_index(library_path, index_path)
    if not entries:
        return []
    entry_vectors = np.stack([_vector(entry["descriptor"]) for entry in entries])
    matches: list[SampleMatch] = []
    for asset in assets:
        if asset.kind != "one_shot":
            continue
        descriptor = asset.metadata.get("descriptor") if isinstance(asset.metadata, dict) else None
        if not isinstance(descriptor, dict):
            continue
        distances = np.linalg.norm(entry_vectors - _vector(descriptor), axis=1)
        for idx in np.argsort(distances)[:max_matches_per_asset]:
            distance = float(distances[int(idx)])
            entry = entries[int(idx)]
            similarity = max(0.0, min(1.0, 1.0 - distance / 2.25))
            matches.append(
                SampleMatch(
                    assetId=asset.id,
                    libraryPath=entry["path"],
                    similarity=round(similarity, 4),
                    durationDifferenceSeconds=round(
                        float(entry["descriptor"].get("duration", 0.0) or 0.0) - float(asset.duration or 0.0),
                        4,
                    ),
                    descriptorDistance=round(distance, 5),
                )
            )
    return matches

