from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import librosa
import numpy as np

from .schemas import AnalysisSummary, SectionSummary
from .utils import downmix, read_audio


KEY_NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
MAJOR_PROFILE = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR_PROFILE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def _tempo_and_beats(y: np.ndarray, sr: int) -> tuple[float, float, np.ndarray]:
    if y.size < sr:
        return 120.0, 0.15, np.array([], dtype=float)
    onset = librosa.onset.onset_strength(y=y, sr=sr)
    if float(np.max(onset)) <= 1e-7:
        return 120.0, 0.12, np.array([], dtype=float)
    tempo, beats = librosa.beat.beat_track(onset_envelope=onset, sr=sr, units="time", trim=False)
    bpm = float(np.atleast_1d(tempo)[0])
    if not np.isfinite(bpm) or bpm <= 0:
        return 120.0, 0.12, np.array([], dtype=float)
    intervals = np.diff(beats)
    if intervals.size >= 3:
        stability = 1.0 - min(float(np.std(intervals) / (np.mean(intervals) + 1e-9)), 1.0)
        confidence = 0.35 + 0.55 * stability
    else:
        confidence = 0.25
    return bpm, max(0.05, min(confidence, 0.92)), beats


def _estimate_key(y: np.ndarray, sr: int) -> tuple[str, float]:
    if y.size < sr:
        return "Unknown", 0.0
    chroma = librosa.feature.chroma_stft(y=y, sr=sr)
    vector = np.mean(chroma, axis=1)
    if np.max(vector) <= 1e-8:
        return "Unknown", 0.0
    vector = vector / (np.linalg.norm(vector) + 1e-9)
    scores: list[tuple[float, str]] = []
    major = MAJOR_PROFILE / np.linalg.norm(MAJOR_PROFILE)
    minor = MINOR_PROFILE / np.linalg.norm(MINOR_PROFILE)
    for i, name in enumerate(KEY_NAMES):
        scores.append((float(np.dot(vector, np.roll(major, i))), f"{name} major"))
        scores.append((float(np.dot(vector, np.roll(minor, i))), f"{name} minor"))
    scores.sort(reverse=True, key=lambda item: item[0])
    top = scores[0]
    runner = scores[1][0] if len(scores) > 1 else 0.0
    confidence = max(0.05, min(0.95, 0.35 + (top[0] - runner) * 2.5))
    return top[1], confidence


def _sections(duration: float, beats: np.ndarray, bpm: float) -> list[SectionSummary]:
    if duration <= 0:
        return []
    if beats.size >= 16:
        beat_duration = 60.0 / max(bpm, 1.0)
        bar_duration = beat_duration * 4.0
        section_duration = bar_duration * 8.0
    else:
        section_duration = max(8.0, duration / 4.0)
    sections: list[SectionSummary] = []
    start = 0.0
    index = 0
    while start < duration - 0.5:
        end = min(duration, start + section_duration)
        label = f"Section {chr(ord('A') + (index % 26))}"
        sections.append(
            SectionSummary(
                id=f"section-{index + 1}",
                label=label,
                start=round(start, 3),
                end=round(end, 3),
                confidence=0.48 if beats.size >= 16 else 0.28,
            )
        )
        index += 1
        start = end
    return sections


def analyze_project(
    instrumental_path: Path,
    drum_path: Path,
    residual_db: float,
    warnings: list[str],
) -> tuple[AnalysisSummary, dict[str, Any]]:
    instrumental, sr = read_audio(instrumental_path)
    drums, _ = read_audio(drum_path)
    y = downmix(instrumental)
    drum_y = downmix(drums)
    bpm_drum, conf_drum, beats = _tempo_and_beats(drum_y, sr)
    bpm_full, conf_full, full_beats = _tempo_and_beats(y, sr)
    if conf_drum >= conf_full:
        bpm = bpm_drum
        bpm_conf = conf_drum
    else:
        bpm = bpm_full
        bpm_conf = conf_full
        beats = full_beats
    key, key_conf = _estimate_key(y, sr)
    duration = float(y.shape[0] / sr)
    analysis = AnalysisSummary(
        bpm=round(bpm, 2),
        bpmConfidence=round(bpm_conf, 3),
        key=key,
        keyConfidence=round(key_conf, 3),
        timeSignature="4/4",
        timeSignatureConfidence=0.62 if beats.size >= 12 else 0.3,
        duration=round(duration, 3),
        sampleRate=sr,
        residualDb=round(residual_db, 2),
        warnings=warnings,
        sections=_sections(duration, beats, bpm),
    )
    beat_payload = {
        "bpm": analysis.bpm,
        "beats": [round(float(x), 5) for x in beats.tolist()],
        "firstDownbeat": round(float(beats[0]), 5) if beats.size else 0.0,
    }
    return analysis, beat_payload

