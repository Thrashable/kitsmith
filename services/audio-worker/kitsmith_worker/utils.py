from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import psutil
import soundfile as sf


AUDIO_EXTENSIONS = {".wav", ".flac", ".mp3", ".m4a", ".aac", ".ogg", ".webm"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sanitize_filename(name: str, fallback: str = "KitSmith_Project") -> str:
    cleaned = re.sub(r"[<>:\"/\\|?*\x00-\x1f]+", "_", name).strip(" ._")
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned[:96] or fallback


def slugify(name: str, fallback: str = "asset") -> str:
    cleaned = sanitize_filename(name, fallback)
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", cleaned)
    return cleaned.strip("._") or fallback


def file_sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def json_dump(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def json_load(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def run_command(args: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, text=True, capture_output=True, timeout=timeout, check=False)


def tool_version(tool: str) -> str:
    resolved = shutil.which(tool)
    if not resolved:
        return "missing"
    result = run_command([resolved, "-version"], timeout=20)
    if result.returncode != 0:
        return f"{tool} present but failed: {result.stderr.strip()[:160]}"
    return result.stdout.splitlines()[0] if result.stdout else f"{tool} present"


def ffprobe_json(path: Path) -> dict[str, Any]:
    exe = shutil.which("ffprobe")
    if not exe:
        raise RuntimeError("FFprobe is missing. Install FFmpeg and ensure ffprobe.exe is on PATH.")
    result = run_command(
        [
            exe,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        timeout=60,
    )
    if result.returncode != 0:
        raise RuntimeError(f"FFprobe could not read this file: {result.stderr.strip()}")
    return json.loads(result.stdout)


def parse_audio_info(path: Path, content_hash: str) -> dict[str, Any]:
    probe = ffprobe_json(path)
    audio_stream = next((s for s in probe.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not audio_stream:
        raise RuntimeError("No audio stream was found in this file.")
    duration = float(audio_stream.get("duration") or probe.get("format", {}).get("duration") or 0)
    sample_rate = int(audio_stream.get("sample_rate") or 0)
    channels = int(audio_stream.get("channels") or 0)
    if duration <= 0 or sample_rate <= 0 or channels <= 0:
        raise RuntimeError("Audio metadata is incomplete; this file may be corrupt or unsupported.")
    return {
        "duration": duration,
        "sampleRate": sample_rate,
        "channels": channels,
        "codec": audio_stream.get("codec_name"),
        "format": probe.get("format", {}).get("format_name"),
        "bitRate": int(probe.get("format", {}).get("bit_rate") or 0) or None,
        "contentHash": content_hash,
    }


def directory_size(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for file_path in path.rglob("*"):
        if file_path.is_file():
            try:
                total += file_path.stat().st_size
            except OSError:
                pass
    return total


def safe_relative_path(base: Path, requested: str) -> Path:
    target = (base / requested).resolve()
    base_resolved = base.resolve()
    if os.path.commonpath([str(base_resolved), str(target)]) != str(base_resolved):
        raise RuntimeError("Requested file is outside the managed project folder.")
    return target


def rms_db(audio: np.ndarray) -> float:
    if audio.size == 0:
        return -120.0
    rms = float(np.sqrt(np.mean(np.square(audio.astype(np.float64))) + 1e-12))
    return 20.0 * math.log10(max(rms, 1e-12))


def peak_normalize(audio: np.ndarray, target: float = 0.95) -> tuple[np.ndarray, float]:
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak <= 1e-9:
        return audio, 1.0
    gain = target / peak
    return np.clip(audio * gain, -1.0, 1.0), gain


def apply_fades(audio: np.ndarray, sr: int, fade_ms: float = 5.0) -> np.ndarray:
    if audio.size == 0:
        return audio
    result = np.array(audio, copy=True)
    fade_samples = max(1, int(sr * fade_ms / 1000.0))
    fade_samples = min(fade_samples, result.shape[0] // 2)
    if fade_samples <= 0:
        return result
    fade_in = np.sin(np.linspace(0, np.pi / 2, fade_samples)) ** 2
    fade_out = fade_in[::-1]
    if result.ndim == 1:
        result[:fade_samples] *= fade_in
        result[-fade_samples:] *= fade_out
    else:
        result[:fade_samples, :] *= fade_in[:, None]
        result[-fade_samples:, :] *= fade_out[:, None]
    return result


def write_wav(path: Path, audio: np.ndarray, sr: int, subtype: str = "PCM_24") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    safe = np.asarray(audio, dtype=np.float32)
    if safe.ndim == 1:
        safe = safe[:, None]
    safe = np.nan_to_num(safe, nan=0.0, posinf=0.0, neginf=0.0)
    sf.write(path, np.clip(safe, -1.0, 1.0), sr, subtype=subtype)


def read_audio(path: Path, always_2d: bool = True) -> tuple[np.ndarray, int]:
    audio, sr = sf.read(path, always_2d=always_2d, dtype="float32")
    return audio, int(sr)


def downmix(audio: np.ndarray) -> np.ndarray:
    if audio.ndim == 1:
        return audio.astype(np.float32)
    return np.mean(audio, axis=1).astype(np.float32)


def to_stereo(mono: np.ndarray, length: int) -> np.ndarray:
    fixed = np.zeros(length, dtype=np.float32)
    take = min(length, mono.shape[0])
    fixed[:take] = mono[:take]
    return np.column_stack([fixed, fixed]).astype(np.float32)


def write_csv(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    rows = list(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def current_memory_mb() -> int:
    return int(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024))


def nvidia_vram_mb() -> int | None:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    result = run_command(
        [exe, "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
        timeout=10,
    )
    if result.returncode != 0:
        return None
    try:
        return int(result.stdout.strip().splitlines()[0])
    except (ValueError, IndexError):
        return None


def python_version() -> str:
    return sys.version.split()[0]
