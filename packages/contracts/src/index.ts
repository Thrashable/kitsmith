export const API_VERSION = "2026-06-kitsmith-v1" as const;

export type QualityPreset = "fast" | "quality" | "ultra";
export type OutputSampleRate = "source" | "44100" | "48000";
export type JobStatus = "created" | "queued" | "running" | "completed" | "failed" | "cancelled";
export type AssetKind =
  | "stem"
  | "one_shot"
  | "loop"
  | "midi"
  | "recreated"
  | "report"
  | "export"
  | "analysis";
export type AssetLabel =
  | "extracted"
  | "cleaned extraction"
  | "recreated"
  | "user-library match"
  | "estimated MIDI"
  | "analysis only";

export interface CreateProjectSettings {
  projectName: string;
  qualityPreset: QualityPreset;
  outputSampleRate: OutputSampleRate;
  includeHiddenVocalStem: boolean;
  exportVocalStem: boolean;
  rightsAccepted: boolean;
  sampleLibraryPath?: string;
}

export interface AudioInfo {
  duration: number;
  sampleRate: number;
  channels: number;
  codec?: string;
  format?: string;
  bitRate?: number;
  contentHash: string;
}

export interface Diagnostics {
  appVersion: string;
  workerVersion: string;
  pythonVersion: string;
  ffmpegVersion: string;
  ffprobeVersion: string;
  torchVersion?: string;
  cudaAvailable: boolean;
  cudaDeviceName?: string;
  cudaDeviceTotalMemoryMb?: number;
  activeProvider: string;
  providers: ProviderStatus[];
  projectStorageBytes: number;
  modelCacheBytes: number;
}

export interface ProviderStatus {
  id: string;
  displayName: string;
  available: boolean;
  device: "cuda" | "cpu" | "unavailable";
  supportedStems: string[];
  notes: string[];
}

export interface JobEvent {
  jobId: string;
  projectId: string;
  status: JobStatus;
  stage: string;
  progress: number;
  message: string;
  elapsedSeconds: number;
  device: "cuda" | "cpu";
  activeModel: string;
  vramMb?: number;
  ramMb?: number;
  createdAt: string;
}

export interface ProjectSummary {
  id: string;
  name: string;
  status: JobStatus;
  stage: string;
  progress: number;
  createdAt: string;
  updatedAt: string;
  audioInfo?: AudioInfo;
  error?: string;
}

export interface AnalysisSummary {
  bpm: number;
  bpmConfidence: number;
  key: string;
  keyConfidence: number;
  timeSignature: string;
  timeSignatureConfidence: number;
  duration: number;
  sampleRate: number;
  residualDb: number;
  warnings: string[];
  sections: SectionSummary[];
}

export interface SectionSummary {
  id: string;
  label: string;
  start: number;
  end: number;
  confidence: number;
}

export interface AssetSummary {
  id: string;
  kind: AssetKind;
  label: AssetLabel;
  category: string;
  name: string;
  relativePath: string;
  previewUrl?: string;
  downloadUrl?: string;
  sourceStem?: string;
  sourceTime?: number;
  duration?: number;
  confidence?: number;
  pitch?: string;
  bpm?: number;
  key?: string;
  bars?: number;
  metadata: Record<string, unknown>;
}

export interface RecipeSummary {
  assetId: string;
  title: string;
  category: string;
  confidence: number;
  evidence: string[];
  steps: string[];
  parameters: Record<string, string | number | boolean>;
  variants: AssetSummary[];
}

export interface SampleMatch {
  assetId: string;
  libraryPath: string;
  similarity: number;
  pitchDifferenceSemitones?: number;
  durationDifferenceSeconds?: number;
  descriptorDistance: number;
}

export interface ProjectDetail extends ProjectSummary {
  settings: CreateProjectSettings;
  jobEvents: JobEvent[];
  analysis?: AnalysisSummary;
  waveforms?: {
    original?: { sampleRate?: number; duration?: number; peaks?: number[] };
    stems?: Record<string, { sampleRate?: number; duration?: number; peaks?: number[] }>;
  };
  assets: AssetSummary[];
  recipes: RecipeSummary[];
  sampleMatches: SampleMatch[];
  exportZipPath?: string;
}

export interface ApiError {
  code: string;
  message: string;
  detail?: string;
  recoverable: boolean;
}
