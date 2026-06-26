from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


QualityPreset = Literal["fast", "quality", "ultra"]
OutputSampleRate = Literal["source", "44100", "48000"]
JobStatus = Literal["created", "queued", "running", "completed", "failed", "cancelled"]
AssetKind = Literal["stem", "one_shot", "loop", "midi", "recreated", "report", "export", "analysis"]
AssetLabel = Literal[
    "extracted",
    "cleaned extraction",
    "recreated",
    "user-library match",
    "estimated MIDI",
    "analysis only",
]


class CreateProjectSettings(BaseModel):
    projectName: str = Field(min_length=1, max_length=120)
    qualityPreset: QualityPreset = "quality"
    outputSampleRate: OutputSampleRate = "source"
    includeHiddenVocalStem: bool = False
    exportVocalStem: bool = False
    rightsAccepted: bool = False
    sampleLibraryPath: str | None = None


class AudioInfo(BaseModel):
    duration: float
    sampleRate: int
    channels: int
    codec: str | None = None
    format: str | None = None
    bitRate: int | None = None
    contentHash: str


class ProviderStatus(BaseModel):
    id: str
    displayName: str
    available: bool
    device: Literal["cuda", "cpu", "unavailable"]
    supportedStems: list[str]
    notes: list[str] = []


class Diagnostics(BaseModel):
    appVersion: str
    workerVersion: str
    pythonVersion: str
    ffmpegVersion: str
    ffprobeVersion: str
    torchVersion: str | None = None
    cudaAvailable: bool
    cudaDeviceName: str | None = None
    cudaDeviceTotalMemoryMb: int | None = None
    activeProvider: str
    providers: list[ProviderStatus]
    projectStorageBytes: int
    modelCacheBytes: int


class JobEvent(BaseModel):
    jobId: str
    projectId: str
    status: JobStatus
    stage: str
    progress: float
    message: str
    elapsedSeconds: float
    device: Literal["cuda", "cpu"]
    activeModel: str
    vramMb: int | None = None
    ramMb: int | None = None
    createdAt: str


class ProjectSummary(BaseModel):
    id: str
    name: str
    status: JobStatus
    stage: str
    progress: float
    createdAt: str
    updatedAt: str
    audioInfo: AudioInfo | None = None
    error: str | None = None


class SectionSummary(BaseModel):
    id: str
    label: str
    start: float
    end: float
    confidence: float


class AnalysisSummary(BaseModel):
    bpm: float
    bpmConfidence: float
    key: str
    keyConfidence: float
    timeSignature: str
    timeSignatureConfidence: float
    duration: float
    sampleRate: int
    residualDb: float
    warnings: list[str]
    sections: list[SectionSummary]


class AssetSummary(BaseModel):
    id: str
    kind: AssetKind
    label: AssetLabel
    category: str
    name: str
    relativePath: str
    previewUrl: str | None = None
    downloadUrl: str | None = None
    sourceStem: str | None = None
    sourceTime: float | None = None
    duration: float | None = None
    confidence: float | None = None
    pitch: str | None = None
    bpm: float | None = None
    key: str | None = None
    bars: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RecipeSummary(BaseModel):
    assetId: str
    title: str
    category: str
    confidence: float
    evidence: list[str]
    steps: list[str]
    parameters: dict[str, str | int | float | bool]
    variants: list[AssetSummary] = Field(default_factory=list)


class SampleMatch(BaseModel):
    assetId: str
    libraryPath: str
    similarity: float
    pitchDifferenceSemitones: float | None = None
    durationDifferenceSeconds: float | None = None
    descriptorDistance: float


class ProjectDetail(ProjectSummary):
    settings: CreateProjectSettings
    jobEvents: list[JobEvent]
    analysis: AnalysisSummary | None = None
    waveforms: dict[str, Any] | None = None
    assets: list[AssetSummary] = Field(default_factory=list)
    recipes: list[RecipeSummary] = Field(default_factory=list)
    sampleMatches: list[SampleMatch] = Field(default_factory=list)
    exportZipPath: str | None = None


class ApiError(BaseModel):
    code: str
    message: str
    detail: str | None = None
    recoverable: bool = True
