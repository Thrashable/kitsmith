from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import librosa
import mido
import numpy as np

from .schemas import AssetSummary
from .utils import downmix, read_audio


DRUM_NOTES = {
    "kick": 36,
    "snare": 38,
    "clap": 39,
    "closed_hat": 42,
    "open_hat": 46,
    "cymbal": 49,
    "percussion": 47,
    "unclassified": 47,
}


def _relative(path: Path, project_dir: Path) -> str:
    return path.resolve().relative_to(project_dir.resolve()).as_posix()


def _seconds_to_ticks(seconds: float, bpm: float, ticks_per_beat: int = 480) -> int:
    beats = seconds / (60.0 / max(bpm, 1.0))
    return int(round(beats * ticks_per_beat))


def write_drum_midi(project_dir: Path, drum_assets: list[AssetSummary], bpm: float) -> AssetSummary | None:
    if not drum_assets:
        return None
    midi = mido.MidiFile(ticks_per_beat=480)
    track = mido.MidiTrack()
    midi.tracks.append(track)
    track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(max(bpm, 1.0)), time=0))
    events: list[tuple[int, mido.Message]] = []
    for asset in drum_assets:
        if (asset.confidence or 0) < 0.32:
            continue
        note = DRUM_NOTES.get(asset.category, 47)
        velocity = int(45 + min(1.0, max(0.0, asset.confidence or 0.4)) * 72)
        tick = _seconds_to_ticks(asset.sourceTime or 0, bpm)
        events.append((tick, mido.Message("note_on", note=note, velocity=velocity, channel=9, time=0)))
        events.append((tick + 48, mido.Message("note_off", note=note, velocity=0, channel=9, time=0)))
    if not events:
        return None
    events.sort(key=lambda item: item[0])
    last = 0
    for tick, message in events:
        message.time = max(0, tick - last)
        track.append(message)
        last = tick
    track.append(mido.MetaMessage("end_of_track", time=0))
    out = project_dir / "assets" / "06_MIDI" / "drums_estimated.mid"
    out.parent.mkdir(parents=True, exist_ok=True)
    midi.save(out)
    return AssetSummary(
        id=str(uuid4()),
        kind="midi",
        label="estimated MIDI",
        category="drums",
        name=out.name,
        relativePath=_relative(out, project_dir),
        confidence=0.62,
        bpm=round(bpm, 2),
        metadata={"mapping": "General MIDI drum notes", "events": len(events) // 2},
    )


def _notes_from_f0(y: np.ndarray, sr: int, bpm: float, fmin: float, fmax: float) -> list[dict[str, float]]:
    f0, voiced_flag, voiced_prob = librosa.pyin(y, fmin=fmin, fmax=fmax, sr=sr, frame_length=2048, hop_length=256)
    times = librosa.frames_to_time(np.arange(f0.shape[0]), sr=sr, hop_length=256)
    notes: list[dict[str, float]] = []
    start_time: float | None = None
    values: list[float] = []
    probs: list[float] = []
    for idx, frequency in enumerate(f0):
        voiced = np.isfinite(frequency) and bool(voiced_flag[idx]) and voiced_prob[idx] > 0.55
        if voiced:
            if start_time is None:
                start_time = float(times[idx])
            values.append(float(frequency))
            probs.append(float(voiced_prob[idx]))
        elif start_time is not None:
            end_time = float(times[idx])
            if end_time - start_time >= 0.08 and values:
                freq = float(np.median(values))
                midi_note = int(round(librosa.hz_to_midi(freq)))
                notes.append(
                    {
                        "start": start_time,
                        "end": end_time,
                        "note": midi_note,
                        "confidence": float(np.mean(probs)),
                    }
                )
            start_time = None
            values = []
            probs = []
    return notes


def write_melodic_midi(project_dir: Path, source_path: Path, stem_name: str, bpm: float, low_note: str, high_note: str) -> AssetSummary | None:
    audio, sr = read_audio(source_path)
    y = downmix(audio)
    if y.size < sr:
        return None
    notes = _notes_from_f0(y, sr, bpm, librosa.note_to_hz(low_note), librosa.note_to_hz(high_note))
    notes = [note for note in notes if note["confidence"] >= 0.56]
    if len(notes) < 2:
        return None
    midi = mido.MidiFile(ticks_per_beat=480)
    track = mido.MidiTrack()
    midi.tracks.append(track)
    track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(max(bpm, 1.0)), time=0))
    events: list[tuple[int, mido.Message]] = []
    for note in notes[:256]:
        start = _seconds_to_ticks(note["start"], bpm)
        end = max(start + 60, _seconds_to_ticks(note["end"], bpm))
        velocity = int(40 + note["confidence"] * 70)
        events.append((start, mido.Message("note_on", note=int(note["note"]), velocity=velocity, time=0)))
        events.append((end, mido.Message("note_off", note=int(note["note"]), velocity=0, time=0)))
    events.sort(key=lambda item: item[0])
    last = 0
    for tick, message in events:
        message.time = max(0, tick - last)
        track.append(message)
        last = tick
    track.append(mido.MetaMessage("end_of_track", time=0))
    out = project_dir / "assets" / "06_MIDI" / f"{stem_name}_estimated.mid"
    out.parent.mkdir(parents=True, exist_ok=True)
    midi.save(out)
    confidence = float(np.mean([note["confidence"] for note in notes]))
    return AssetSummary(
        id=str(uuid4()),
        kind="midi",
        label="estimated MIDI",
        category=stem_name,
        name=out.name,
        relativePath=_relative(out, project_dir),
        confidence=round(min(confidence, 0.86), 3),
        bpm=round(bpm, 2),
        metadata={
            "notes": len(notes),
            "warning": "Monophonic pitch estimate; complex polyphony is intentionally skipped.",
        },
    )

