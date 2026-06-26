from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import numpy as np

from .schemas import AudioInfo
from .utils import downmix, parse_audio_info, read_audio, run_command, write_wav


def decode_to_working(input_path: Path, output_path: Path, requested_sample_rate: str, audio_info: AudioInfo) -> int:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is missing. Install FFmpeg and ensure ffmpeg.exe is on PATH.")
    target_sr = audio_info.sampleRate if requested_sample_rate == "source" else int(requested_sample_rate)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    args = [
        ffmpeg,
        "-y",
        "-v",
        "error",
        "-i",
        str(input_path),
        "-vn",
        "-ac",
        "2",
        "-ar",
        str(target_sr),
        "-c:a",
        "pcm_f32le",
        str(output_path),
    ]
    result = run_command(args, timeout=max(120, int(audio_info.duration * 4)))
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg decode failed: {result.stderr.strip()}")
    return target_sr


def waveform_peaks(path: Path, points: int = 1800) -> dict[str, Any]:
    audio, sr = read_audio(path)
    mono = downmix(audio)
    if mono.size == 0:
        return {"sampleRate": sr, "duration": 0, "peaks": []}
    window = max(1, int(np.ceil(mono.shape[0] / points)))
    padded = np.pad(mono, (0, window - (mono.shape[0] % window)) if mono.shape[0] % window else (0, 0))
    frames = padded.reshape(-1, window)
    peaks = np.max(np.abs(frames), axis=1)
    return {
        "sampleRate": sr,
        "duration": float(mono.shape[0] / sr),
        "peaks": [round(float(x), 5) for x in peaks[:points]],
    }


def asset_descriptor(path: Path) -> dict[str, float]:
    import librosa

    audio, sr = read_audio(path)
    mono = downmix(audio)
    if mono.size == 0:
        return {
            "duration": 0.0,
            "rms": 0.0,
            "centroid": 0.0,
            "rolloff": 0.0,
            "flatness": 0.0,
            "zcr": 0.0,
            "peak": 0.0,
        }
    max_samples = min(mono.shape[0], sr * 8)
    y = mono[:max_samples]
    centroid = float(np.mean(librosa.feature.spectral_centroid(y=y, sr=sr)))
    rolloff = float(np.mean(librosa.feature.spectral_rolloff(y=y, sr=sr)))
    flatness = float(np.mean(librosa.feature.spectral_flatness(y=y)))
    zcr = float(np.mean(librosa.feature.zero_crossing_rate(y)))
    rms = float(np.sqrt(np.mean(np.square(y)) + 1e-12))
    peak = float(np.max(np.abs(y)))
    return {
        "duration": float(mono.shape[0] / sr),
        "rms": rms,
        "centroid": centroid,
        "rolloff": rolloff,
        "flatness": flatness,
        "zcr": zcr,
        "peak": peak,
    }


def copy_audio_lossless(src: Path, dst: Path) -> None:
    audio, sr = read_audio(src)
    write_wav(dst, audio, sr, subtype="PCM_24")

