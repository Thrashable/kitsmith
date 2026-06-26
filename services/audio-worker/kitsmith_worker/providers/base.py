from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol


ProgressFn = Callable[[str, float, str], None]
CancelFn = Callable[[], bool]


@dataclass(frozen=True)
class SeparationResult:
    provider_id: str
    model_id: str
    device: str
    stem_paths: dict[str, Path]
    instrumental_path: Path
    residual_db: float
    stem_confidence: dict[str, float]
    warnings: list[str]


class SeparationProvider(Protocol):
    id: str
    display_name: str
    supported_stems: set[str]

    def is_available(self) -> bool:
        ...

    def separate(
        self,
        audio_path: Path,
        output_dir: Path,
        preset: str,
        progress: ProgressFn,
        cancel: CancelFn,
    ) -> SeparationResult:
        ...

