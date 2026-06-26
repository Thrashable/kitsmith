from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import numpy as np

from .schemas import AssetSummary, RecipeSummary
from .utils import apply_fades, write_wav


def _relative(path: Path, project_dir: Path) -> str:
    return path.resolve().relative_to(project_dir.resolve()).as_posix()


def _env(length: int, attack: int, decay: int, sustain: float = 0.0) -> np.ndarray:
    attack = max(1, min(attack, length))
    decay = max(1, min(decay, max(1, length - attack)))
    env = np.zeros(length, dtype=np.float32)
    env[:attack] = np.linspace(0, 1, attack)
    env[attack : attack + decay] = np.linspace(1, sustain, decay)
    if attack + decay < length:
        env[attack + decay :] = sustain
    return env


def synth_variant(category: str, sr: int, duration: float, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    length = max(int(sr * duration), int(sr * 0.08))
    t = np.arange(length) / sr
    if category == "kick":
        freq = np.linspace(92, 43, length)
        phase = 2 * np.pi * np.cumsum(freq) / sr
        audio = np.sin(phase) * _env(length, int(0.006 * sr), int(0.42 * sr))
        audio += 0.12 * rng.normal(0, 1, length) * _env(length, int(0.002 * sr), int(0.025 * sr))
    elif category in {"808_bass", "bass_one_shot"}:
        freq = 49 if category == "808_bass" else 65
        audio = np.sin(2 * np.pi * freq * t) * _env(length, int(0.015 * sr), int(duration * sr * 0.75), sustain=0.08)
        audio = np.tanh(audio * 2.2) * 0.82
    elif category in {"snare", "clap"}:
        noise = rng.normal(0, 1, length)
        tone = np.sin(2 * np.pi * 190 * t)
        audio = noise * _env(length, int(0.004 * sr), int(0.22 * sr)) * 0.55
        audio += tone * _env(length, int(0.003 * sr), int(0.12 * sr)) * 0.28
    elif category in {"closed_hat", "open_hat", "cymbal"}:
        noise = rng.normal(0, 1, length)
        audio = noise - np.concatenate([[0], noise[:-1]])
        decay = int((0.09 if category == "closed_hat" else 0.55) * sr)
        audio *= _env(length, int(0.001 * sr), decay)
    else:
        base = np.sin(2 * np.pi * 220 * t) + 0.35 * np.sin(2 * np.pi * 440 * t)
        audio = base * _env(length, int(0.01 * sr), int(0.6 * sr), sustain=0.05)
    peak = float(np.max(np.abs(audio)) + 1e-9)
    stereo = np.column_stack([audio / peak * 0.82, audio / peak * 0.82]).astype(np.float32)
    return stereo


def recipe_for_asset(asset: AssetSummary) -> tuple[list[str], list[str], dict[str, str | int | float | bool]]:
    descriptor = asset.metadata.get("descriptor", {}) if isinstance(asset.metadata, dict) else {}
    centroid = descriptor.get("centroid", 0) if isinstance(descriptor, dict) else 0
    evidence = [
        f"Classified as {asset.category} with confidence {asset.confidence or 0:.2f}.",
        f"Estimated source time {asset.sourceTime or 0:.2f}s from {asset.sourceStem or 'unknown'} stem.",
    ]
    if centroid:
        evidence.append(f"Spectral centroid around {float(centroid):.0f} Hz.")
    if asset.category in {"kick", "808_bass", "bass_one_shot"}:
        steps = [
            "Start with a sine oscillator or clean triangle oscillator.",
            "Shape a fast attack and a pitch envelope that drops into the target note.",
            "Add light saturation until the low end is audible on small speakers.",
            "Use short decay for kicks and longer decay for 808-style material.",
        ]
        params = {"oscillator": "sine", "filter": "low-pass 120-220 Hz", "saturation": "soft clip 5-20%"}
    elif asset.category in {"snare", "clap"}:
        steps = [
            "Layer filtered white noise with a short low-mid body tone.",
            "Use a fast attack and decay between 120 ms and 320 ms.",
            "Shape the transient before compression so the hit stays crisp.",
            "Add a short room reverb only after the dry hit feels balanced.",
        ]
        params = {"noise": "white/pink", "body": "180-240 Hz sine", "reverb": "short room 0.3-0.8 s"}
    elif asset.category in {"closed_hat", "open_hat", "cymbal"}:
        steps = [
            "Use high-passed noise or metallic oscillator partials.",
            "Keep low frequencies filtered out before saturation.",
            "Tune decay short for closed hats and longer for open hats/cymbals.",
            "Add stereo width after the envelope, not before.",
        ]
        params = {"source": "noise/metallic partials", "filter": "high-pass 4-8 kHz", "decay_ms": 80 if asset.category == "closed_hat" else 450}
    else:
        steps = [
            "Start with a simple oscillator or sampled texture matching the measured pitch range.",
            "Use the measured envelope as the amplitude shape.",
            "Filter to match the observed brightness, then add subtle width and space.",
        ]
        params = {"source": "simple pluck/pad", "filter": "match brightness", "width": "10-35%"}
    return evidence, steps, params


def create_recreations(project_dir: Path, assets: list[AssetSummary], sample_rate: int) -> tuple[list[RecipeSummary], list[AssetSummary]]:
    recipes: list[RecipeSummary] = []
    recreated_assets: list[AssetSummary] = []
    candidates = [asset for asset in assets if asset.kind == "one_shot" and (asset.confidence or 0) >= 0.35][:18]
    for index, asset in enumerate(candidates):
        evidence, steps, params = recipe_for_asset(asset)
        variants: list[AssetSummary] = []
        for variant in range(1, 3):
            duration = min(max(asset.duration or 0.35, 0.12), 2.5)
            audio = synth_variant(asset.category, sample_rate, duration, seed=index * 11 + variant)
            path = project_dir / "assets" / "07_Recreated_Sounds" / f"{asset.category}_recreated_{index + 1:03d}_v{variant}.wav"
            write_wav(path, apply_fades(audio, sample_rate, fade_ms=4), sample_rate)
            recreated = AssetSummary(
                id=str(uuid4()),
                kind="recreated",
                label="recreated",
                category=asset.category,
                name=path.name,
                relativePath=_relative(path, project_dir),
                sourceStem=asset.sourceStem,
                sourceTime=asset.sourceTime,
                duration=round(duration, 4),
                confidence=max(0.25, round((asset.confidence or 0.35) - 0.08, 3)),
                pitch=asset.pitch,
                metadata={"basedOnAssetId": asset.id, "synthesisEngine": "kitsmith-basic-v1"},
            )
            variants.append(recreated)
            recreated_assets.append(recreated)
        recipes.append(
            RecipeSummary(
                assetId=asset.id,
                title=f"Recreate {asset.category.replace('_', ' ')} from {asset.name}",
                category=asset.category,
                confidence=max(0.25, round((asset.confidence or 0.35) - 0.05, 3)),
                evidence=evidence,
                steps=steps,
                parameters=params,
                variants=variants,
            )
        )
    return recipes, recreated_assets

