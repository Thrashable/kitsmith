from __future__ import annotations

import platform
import shutil
from typing import Any

from . import __version__
from .config import MODEL_CACHE_DIR, PROJECTS_DIR
from .schemas import Diagnostics, ProviderStatus
from .utils import directory_size, python_version, run_command, tool_version


def torch_diagnostics() -> dict[str, Any]:
    try:
        import torch
    except Exception as exc:  # pragma: no cover - depends on local install
        return {
            "torchVersion": None,
            "cudaAvailable": False,
            "cudaDeviceName": None,
            "cudaDeviceTotalMemoryMb": None,
            "notes": [f"PyTorch not available: {exc}"],
        }
    cuda_available = bool(torch.cuda.is_available())
    device_name = None
    total_mb = None
    if cuda_available:
        device = torch.cuda.current_device()
        device_name = torch.cuda.get_device_name(device)
        total_mb = int(torch.cuda.get_device_properties(device).total_memory / (1024 * 1024))
    return {
        "torchVersion": str(torch.__version__),
        "cudaAvailable": cuda_available,
        "cudaDeviceName": device_name,
        "cudaDeviceTotalMemoryMb": total_mb,
        "notes": [],
    }


def external_provider_status() -> ProviderStatus:
    notes: list[str] = [
        "Optional ML provider slot. Install and configure a maintained separation package plus model weights to enable.",
        "Large model downloads are opt-in and are not bundled with source.",
    ]
    available = False
    try:
        import audio_separator  # type: ignore  # noqa: F401

        available = True
        notes = ["audio-separator import succeeded; configure model registry before production inference."]
    except Exception:
        pass
    return ProviderStatus(
        id="external-ml",
        displayName="External ML Separation Provider",
        available=available,
        device="cuda" if torch_diagnostics()["cudaAvailable"] and available else ("cpu" if available else "unavailable"),
        supportedStems=["vocals", "drums", "bass", "guitar", "piano", "other"],
        notes=notes,
    )


def collect_diagnostics() -> Diagnostics:
    torch_info = torch_diagnostics()
    providers = [
        ProviderStatus(
            id="dsp-lite",
            displayName="KitSmith DSP Lite",
            available=True,
            device="cuda" if torch_info["cudaAvailable"] else "cpu",
            supportedStems=["instrumental", "drums", "bass", "guitar", "piano", "other", "vocals"],
            notes=[
                "Deterministic local DSP provider used for tests and no-model workflows.",
                "Uses CUDA-backed PyTorch tensor operations when PyTorch CUDA is installed; otherwise CPU DSP.",
            ],
        ),
        external_provider_status(),
    ]
    return Diagnostics(
        appVersion="0.1.0",
        workerVersion=__version__,
        pythonVersion=f"{python_version()} ({platform.system()})",
        ffmpegVersion=tool_version("ffmpeg"),
        ffprobeVersion=tool_version("ffprobe"),
        torchVersion=torch_info["torchVersion"],
        cudaAvailable=torch_info["cudaAvailable"],
        cudaDeviceName=torch_info["cudaDeviceName"],
        cudaDeviceTotalMemoryMb=torch_info["cudaDeviceTotalMemoryMb"],
        activeProvider="dsp-lite",
        providers=providers,
        projectStorageBytes=directory_size(PROJECTS_DIR),
        modelCacheBytes=directory_size(MODEL_CACHE_DIR),
    )

