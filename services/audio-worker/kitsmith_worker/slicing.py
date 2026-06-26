from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import uuid4

import librosa
import numpy as np

from .audio_io import asset_descriptor
from .schemas import AssetSummary
from .utils import apply_fades, downmix, peak_normalize, read_audio, slugify, write_wav


DRUM_FOLDERS = {
    "kick": "02_Drum_One_Shots/Kicks",
    "snare": "02_Drum_One_Shots/Snares",
    "clap": "02_Drum_One_Shots/Claps",
    "closed_hat": "02_Drum_One_Shots/Hats",
    "open_hat": "02_Drum_One_Shots/Hats",
    "cymbal": "02_Drum_One_Shots/Cymbals",
    "percussion": "02_Drum_One_Shots/Percussion",
    "unclassified": "02_Drum_One_Shots/Percussion",
}


def _relative_asset_path(path: Path, project_dir: Path) -> str:
    return path.resolve().relative_to(project_dir.resolve()).as_posix()


def classify_drum_slice(y: np.ndarray, sr: int) -> tuple[str, float, dict[str, float]]:
    if y.size == 0:
        return "unclassified", 0.0, {}
    spectrum = np.abs(np.fft.rfft(y * np.hanning(y.shape[0])))
    freqs = np.fft.rfftfreq(y.shape[0], 1 / sr)
    total = float(np.sum(spectrum) + 1e-9)
    low = float(np.sum(spectrum[freqs < 180]) / total)
    mid = float(np.sum(spectrum[(freqs >= 180) & (freqs < 4500)]) / total)
    high = float(np.sum(spectrum[freqs >= 4500]) / total)
    centroid = float(np.sum(freqs * spectrum) / total)
    duration = y.shape[0] / sr
    zcr = float(np.mean(librosa.feature.zero_crossing_rate(y)))
    flatness = float(np.mean(librosa.feature.spectral_flatness(y=y)))
    if low > 0.42 and centroid < 900:
        return "kick", min(0.95, 0.55 + low), {"low": low, "mid": mid, "high": high, "centroid": centroid, "zcr": zcr, "flatness": flatness}
    if high > 0.52 and duration < 0.18:
        return "closed_hat", min(0.9, 0.48 + high), {"low": low, "mid": mid, "high": high, "centroid": centroid, "zcr": zcr, "flatness": flatness}
    if high > 0.42 and duration >= 0.18:
        return "open_hat" if duration < 0.65 else "cymbal", min(0.88, 0.43 + high), {"low": low, "mid": mid, "high": high, "centroid": centroid, "zcr": zcr, "flatness": flatness}
    if mid > 0.48 and flatness > 0.12:
        return "snare", min(0.86, 0.42 + mid + flatness * 0.4), {"low": low, "mid": mid, "high": high, "centroid": centroid, "zcr": zcr, "flatness": flatness}
    if mid > 0.4 and zcr > 0.08:
        return "clap", 0.52, {"low": low, "mid": mid, "high": high, "centroid": centroid, "zcr": zcr, "flatness": flatness}
    return "percussion", 0.38, {"low": low, "mid": mid, "high": high, "centroid": centroid, "zcr": zcr, "flatness": flatness}


def extract_drum_one_shots(project_dir: Path, drum_path: Path, max_hits: int = 48) -> list[AssetSummary]:
    audio, sr = read_audio(drum_path)
    y = downmix(audio)
    if y.size < sr // 2:
        return []
    onset_samples = librosa.onset.onset_detect(y=y, sr=sr, units="samples", backtrack=True, wait=1)
    if onset_samples.size == 0:
        return []
    assets: list[AssetSummary] = []
    starts = sorted(set(int(x) for x in onset_samples.tolist()))
    for index, onset in enumerate(starts[: max_hits * 2]):
        start = max(0, onset - int(0.012 * sr))
        next_onset = starts[index + 1] if index + 1 < len(starts) else min(y.shape[0], onset + int(0.8 * sr))
        hard_end = min(y.shape[0], start + int(1.25 * sr), next_onset + int(0.12 * sr))
        segment = audio[start:hard_end]
        mono = downmix(segment)
        if mono.shape[0] < int(0.025 * sr) or float(np.max(np.abs(mono))) < 0.01:
            continue
        category, confidence, features = classify_drum_slice(mono, sr)
        category_dir = project_dir / "assets" / DRUM_FOLDERS.get(category, DRUM_FOLDERS["unclassified"])
        name = f"{category}_{len(assets) + 1:03d}_{start / sr:07.2f}s.wav"
        path = category_dir / name
        normalized, gain = peak_normalize(apply_fades(segment, sr), 0.92)
        write_wav(path, normalized, sr)
        descriptor = asset_descriptor(path)
        asset_id = str(uuid4())
        assets.append(
            AssetSummary(
                id=asset_id,
                kind="one_shot",
                label="cleaned extraction",
                category=category,
                name=name,
                relativePath=_relative_asset_path(path, project_dir),
                sourceStem="drums",
                sourceTime=round(start / sr, 4),
                duration=round(segment.shape[0] / sr, 4),
                confidence=round(confidence, 3),
                metadata={
                    "features": features,
                    "descriptor": descriptor,
                    "exportGain": round(gain, 5),
                },
            )
        )
        if len(assets) >= max_hits:
            break
    return assets


def _pitch_name(frequency: float | None) -> str | None:
    if not frequency or not np.isfinite(frequency) or frequency <= 0:
        return None
    midi = int(round(69 + 12 * np.log2(frequency / 440.0)))
    names = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
    return f"{names[midi % 12]}{midi // 12 - 1}"


def extract_bass_one_shots(project_dir: Path, bass_path: Path, max_hits: int = 24) -> list[AssetSummary]:
    audio, sr = read_audio(bass_path)
    y = downmix(audio)
    if y.size < sr:
        return []
    intervals = librosa.effects.split(y, top_db=32, frame_length=2048, hop_length=256)
    assets: list[AssetSummary] = []
    for start, end in intervals[: max_hits * 2]:
        duration = (end - start) / sr
        if duration < 0.08 or duration > 3.5:
            continue
        segment = audio[start:end]
        mono = downmix(segment)
        f0, voiced_flag, voiced_prob = librosa.pyin(mono, fmin=librosa.note_to_hz("A0"), fmax=librosa.note_to_hz("C4"), sr=sr)
        voiced = f0[np.isfinite(f0)]
        pitch = _pitch_name(float(np.median(voiced))) if voiced.size else None
        confidence = float(np.nanmean(voiced_prob)) if voiced_prob.size else 0.2
        category_dir = project_dir / "assets" / "03_Bass_And_808"
        name = f"bass_{len(assets) + 1:03d}_{start / sr:07.2f}s.wav"
        path = category_dir / name
        normalized, gain = peak_normalize(apply_fades(segment, sr), 0.9)
        write_wav(path, normalized, sr)
        assets.append(
            AssetSummary(
                id=str(uuid4()),
                kind="one_shot",
                label="cleaned extraction",
                category="808_bass" if duration > 0.35 else "bass_one_shot",
                name=name,
                relativePath=_relative_asset_path(path, project_dir),
                sourceStem="bass",
                sourceTime=round(start / sr, 4),
                duration=round(duration, 4),
                confidence=round(max(0.25, min(confidence, 0.88)), 3),
                pitch=pitch,
                metadata={"descriptor": asset_descriptor(path), "exportGain": round(gain, 5)},
            )
        )
        if len(assets) >= max_hits:
            break
    return assets


def create_loops(
    project_dir: Path,
    stem_paths: dict[str, Path],
    beat_payload: dict[str, Any],
    bpm: float,
    key: str,
) -> list[AssetSummary]:
    beats = beat_payload.get("beats") or []
    if len(beats) < 8:
        return []
    assets: list[AssetSummary] = []
    loop_specs = [
        ("drums", "05_Loops/Drums", 4),
        ("bass", "05_Loops/Bass", 4),
        ("instrumental", "05_Loops/Melody", 4),
        ("other", "05_Loops/FX", 2),
    ]
    for stem, folder, bars in loop_specs:
        path = stem_paths.get(stem)
        if not path:
            continue
        audio, sr = read_audio(path)
        beats_per_loop = bars * 4
        for loop_index, beat_start_index in enumerate(range(0, min(len(beats) - beats_per_loop, 32), beats_per_loop)):
            start = int(float(beats[beat_start_index]) * sr)
            end = int(float(beats[beat_start_index + beats_per_loop]) * sr)
            if end <= start or end > audio.shape[0]:
                continue
            segment = audio[start:end]
            if float(np.sqrt(np.mean(np.square(segment)) + 1e-12)) < 0.008:
                continue
            loop_path = project_dir / "assets" / folder / f"{stem}_loop_{bars}bar_{loop_index + 1:02d}.wav"
            write_wav(loop_path, apply_fades(segment, sr, fade_ms=12), sr)
            assets.append(
                AssetSummary(
                    id=str(uuid4()),
                    kind="loop",
                    label="cleaned extraction",
                    category=stem if stem != "instrumental" else "melody",
                    name=loop_path.name,
                    relativePath=_relative_asset_path(loop_path, project_dir),
                    sourceStem=stem,
                    sourceTime=round(start / sr, 4),
                    duration=round((end - start) / sr, 4),
                    confidence=0.68 if stem in {"drums", "bass"} else 0.48,
                    bpm=round(bpm, 2),
                    key=key if stem not in {"drums", "other"} else None,
                    bars=bars,
                    metadata={"crossfade": True, "descriptor": asset_descriptor(loop_path)},
                )
            )
            break
    return assets
