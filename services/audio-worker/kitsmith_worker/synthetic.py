from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from .utils import write_wav


def _adsr(length: int, sr: int, attack_ms: float, decay_ms: float) -> np.ndarray:
    attack = max(1, int(sr * attack_ms / 1000))
    decay = max(1, int(sr * decay_ms / 1000))
    env = np.zeros(length, dtype=np.float32)
    env[:attack] = np.linspace(0, 1, attack)
    end = min(length, attack + decay)
    env[attack:end] = np.linspace(1, 0, end - attack)
    return env


def _add(target: np.ndarray, start: int, clip: np.ndarray) -> None:
    end = min(target.shape[0], start + clip.shape[0])
    if end > start:
        target[start:end] += clip[: end - start]


def generate_synthetic_song(path: Path, bpm: float = 120.0, sr: int = 44100, bars: int = 8) -> Path:
    beat = 60.0 / bpm
    duration = bars * 4 * beat
    length = int(duration * sr)
    rng = np.random.default_rng(20260619)
    left = np.zeros(length, dtype=np.float32)
    right = np.zeros(length, dtype=np.float32)
    t = np.arange(length) / sr
    chord_freqs = [261.63, 329.63, 392.0]
    pad = sum(np.sin(2 * np.pi * freq * t) for freq in chord_freqs) / len(chord_freqs)
    pad *= 0.10 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.12 * t))
    left += pad * 0.85
    right += pad * 1.05
    melody_notes = [523.25, 587.33, 659.25, 783.99, 659.25, 587.33, 523.25, 392.0]
    for idx, freq in enumerate(melody_notes * 2):
        start = int(idx * beat * 2 * sr)
        note_len = int(beat * 1.4 * sr)
        local_t = np.arange(note_len) / sr
        env = _adsr(note_len, sr, 8, 520)
        note = np.sin(2 * np.pi * freq * local_t) * env * 0.18
        _add(left, start, note * 1.05)
        _add(right, start, note * 0.8)
    for beat_index in range(bars * 4):
        beat_start = int(beat_index * beat * sr)
        kick_len = int(0.42 * sr)
        kt = np.arange(kick_len) / sr
        kfreq = np.linspace(105, 45, kick_len)
        kick = np.sin(2 * np.pi * np.cumsum(kfreq) / sr) * _adsr(kick_len, sr, 2, 360) * 0.72
        if beat_index % 4 in {0, 2}:
            _add(left, beat_start, kick)
            _add(right, beat_start, kick)
        bass_freq = 55 if (beat_index // 4) % 2 == 0 else 65.41
        bass_len = int(beat * 0.92 * sr)
        bt = np.arange(bass_len) / sr
        bass = np.sin(2 * np.pi * bass_freq * bt) * _adsr(bass_len, sr, 12, 700) * 0.42
        bass = np.tanh(bass * 1.8)
        _add(left, beat_start, bass)
        _add(right, beat_start, bass)
        if beat_index % 4 in {1, 3}:
            snare_len = int(0.32 * sr)
            noise = rng.normal(0, 1, snare_len).astype(np.float32)
            snare = noise * _adsr(snare_len, sr, 2, 210) * 0.32
            body = np.sin(2 * np.pi * 190 * np.arange(snare_len) / sr) * _adsr(snare_len, sr, 2, 120) * 0.16
            _add(left, beat_start, snare + body)
            _add(right, beat_start, (snare + body) * 0.92)
        for hat_offset in [0.0, 0.5]:
            hat_start = beat_start + int(hat_offset * beat * sr)
            hat_len = int(0.08 * sr)
            noise = rng.normal(0, 1, hat_len).astype(np.float32)
            hat = (noise - np.concatenate([[0.0], noise[:-1]])) * _adsr(hat_len, sr, 1, 55) * 0.13
            _add(left, hat_start, hat * 0.75)
            _add(right, hat_start, hat * 1.12)
    voice = np.sin(2 * np.pi * (230 + 18 * np.sin(2 * np.pi * 5.2 * t)) * t)
    voice *= 0.10 * (np.sin(2 * np.pi * (1 / (beat * 4)) * t) > 0).astype(np.float32)
    left += voice * 0.75
    right += voice * 0.9
    stereo = np.column_stack([left, right])
    peak = np.max(np.abs(stereo)) + 1e-9
    stereo = stereo / peak * 0.92
    write_wav(path, stereo, sr)
    return path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", nargs="?", default="tests/fixtures/kitsmith_synthetic_song.wav")
    args = parser.parse_args()
    generate_synthetic_song(Path(args.path).resolve())


if __name__ == "__main__":
    main()

