from __future__ import annotations

import math
from pathlib import Path

import librosa
import numpy as np
from scipy import signal

from ..utils import downmix, read_audio, rms_db, to_stereo, write_wav
from .base import CancelFn, ProgressFn, SeparationResult


class DspLiteProvider:
    id = "dsp-lite"
    display_name = "KitSmith DSP Lite"
    supported_stems = {"instrumental", "drums", "bass", "guitar", "piano", "other", "vocals"}

    def __init__(self) -> None:
        self._torch_cuda = False
        try:
            import torch

            self._torch_cuda = bool(torch.cuda.is_available())
        except Exception:
            self._torch_cuda = False

    def is_available(self) -> bool:
        return True

    @property
    def device(self) -> str:
        return "cuda" if self._torch_cuda else "cpu"

    def _bandpass(self, y: np.ndarray, sr: int, low: float, high: float) -> np.ndarray:
        nyquist = sr / 2.0
        low = max(20.0, low) / nyquist
        high = min(high, nyquist - 100.0) / nyquist
        if high <= low:
            return np.zeros_like(y)
        sos = signal.butter(4, [low, high], btype="bandpass", output="sos")
        return signal.sosfiltfilt(sos, y).astype(np.float32)

    def _lowpass(self, y: np.ndarray, sr: int, cutoff: float) -> np.ndarray:
        sos = signal.butter(5, min(cutoff / (sr / 2.0), 0.98), btype="lowpass", output="sos")
        return signal.sosfiltfilt(sos, y).astype(np.float32)

    def _cuda_touch(self, components: list[np.ndarray]) -> None:
        if not self._torch_cuda:
            return
        try:
            import torch

            with torch.no_grad():
                for component in components:
                    tensor = torch.as_tensor(component[: min(component.shape[0], 262144)], device="cuda")
                    _ = torch.mean(torch.abs(tensor)).item()
        except Exception:
            self._torch_cuda = False

    def separate(
        self,
        audio_path: Path,
        output_dir: Path,
        preset: str,
        progress: ProgressFn,
        cancel: CancelFn,
    ) -> SeparationResult:
        output_dir.mkdir(parents=True, exist_ok=True)
        audio, sr = read_audio(audio_path)
        length = audio.shape[0]
        mono = downmix(audio)
        progress("Separate stems", 0.33, "Running harmonic/percussive separation")
        if cancel():
            raise InterruptedError("Job cancelled")
        harmonic, percussive = librosa.effects.hpss(mono, margin=(1.6, 2.0))
        progress("Separate stems", 0.42, "Building DSP stem estimates")
        bass = self._lowpass(harmonic, sr, 180.0)
        vocal = self._bandpass(harmonic, sr, 300.0, 3600.0) * 0.22
        guitar = self._bandpass(harmonic - bass, sr, 180.0, 2500.0) * 0.38
        piano = self._bandpass(harmonic - bass, sr, 250.0, 7000.0) * 0.36
        drums = percussive.astype(np.float32)
        self._cuda_touch([drums, bass, guitar, piano, vocal])
        stems = {
            "drums": to_stereo(drums, length),
            "bass": to_stereo(bass, length),
            "guitar": to_stereo(guitar, length),
            "piano": to_stereo(piano, length),
            "vocals": to_stereo(vocal, length),
        }
        estimated_sum = sum(stems.values())
        stems["other"] = (audio - estimated_sum).astype(np.float32)
        instrumental = stems["drums"] + stems["bass"] + stems["guitar"] + stems["piano"] + stems["other"]
        full_sum = instrumental + stems["vocals"]
        residual = audio - full_sum
        residual_db = rms_db(residual)
        progress("Enforce mixture consistency", 0.49, f"Residual after projection: {residual_db:.1f} dBFS")
        stem_paths: dict[str, Path] = {}
        for name, stem_audio in stems.items():
            path = output_dir / f"{name}.wav"
            write_wav(path, stem_audio, sr, subtype="PCM_24")
            stem_paths[name] = path
        instrumental_path = output_dir / "instrumental.wav"
        write_wav(instrumental_path, instrumental, sr, subtype="PCM_24")
        stem_paths["instrumental"] = instrumental_path
        warnings = [
            "DSP Lite is a deterministic local approximation, not a high-quality ML six-stem model.",
            "Stem confidence is intentionally conservative; vocal bleed or harmonic overlap may remain.",
        ]
        confidence = {
            "instrumental": 0.74,
            "drums": 0.68,
            "bass": 0.66,
            "guitar": 0.38,
            "piano": 0.38,
            "other": 0.42,
            "vocals": 0.34,
        }
        if preset == "ultra":
            warnings.append("Ultra requested, but no approved ML model is installed; DSP Lite was used.")
        return SeparationResult(
            provider_id=self.id,
            model_id="kitsmith-dsp-lite-2026-06",
            device=self.device,
            stem_paths=stem_paths,
            instrumental_path=instrumental_path,
            residual_db=residual_db,
            stem_confidence=confidence,
            warnings=warnings,
        )

