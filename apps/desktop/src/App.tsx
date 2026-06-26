import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Activity,
  AlertTriangle,
  Archive,
  AudioLines,
  Check,
  Download,
  FileAudio,
  Gauge,
  HardDrive,
  Library,
  Mic,
  Pause,
  Play,
  RefreshCw,
  Scissors,
  Settings,
  Square,
  Upload,
  Wand2,
  X
} from "lucide-react";
import type {
  AssetSummary,
  CreateProjectSettings,
  Diagnostics,
  ProjectDetail,
  ProjectSummary,
  QualityPreset
} from "@kitsmith/contracts";
import { confidenceLabel, formatBytes, formatTime } from "@kitsmith/ui";
import {
  API_BASE,
  cancelProject,
  createProject,
  fileUrl,
  getDiagnostics,
  getManifest,
  getProject,
  listProjects,
  startProject
} from "./api";

type TabId = "overview" | "stems" | "oneshots" | "loops" | "midi" | "recreate" | "matches" | "export" | "diagnostics";

const tabs: { id: TabId; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "stems", label: "Stems" },
  { id: "oneshots", label: "One-shots" },
  { id: "loops", label: "Loops" },
  { id: "midi", label: "MIDI" },
  { id: "recreate", label: "Recreate" },
  { id: "matches", label: "Sample matches" },
  { id: "export", label: "Export" },
  { id: "diagnostics", label: "Diagnostics" }
];

const defaultSettings: CreateProjectSettings = {
  projectName: "Untitled Kit",
  qualityPreset: "quality",
  outputSampleRate: "source",
  includeHiddenVocalStem: false,
  exportVocalStem: false,
  rightsAccepted: false,
  sampleLibraryPath: ""
};

function parseError(error: unknown): string {
  if (error instanceof Error) {
    try {
      const parsed = JSON.parse(error.message);
      return parsed.detail || error.message;
    } catch {
      return error.message;
    }
  }
  return "Something went wrong.";
}

function Waveform({ peaks, active = false }: { peaks?: number[]; active?: boolean }) {
  const values = peaks && peaks.length > 0 ? peaks : new Array(96).fill(0.02);
  const bins = 140;
  const sample = Array.from({ length: Math.min(bins, values.length) }, (_, index) => {
    const start = Math.floor((index / Math.min(bins, values.length)) * values.length);
    const end = Math.max(start + 1, Math.floor(((index + 1) / Math.min(bins, values.length)) * values.length));
    return Math.max(...values.slice(start, end));
  });
  return (
    <div className={`waveform ${active ? "waveformActive" : ""}`} aria-hidden="true">
      {sample.map((value, index) => (
        <span key={index} style={{ height: `${Math.max(5, Math.min(100, value * 100))}%` }} />
      ))}
    </div>
  );
}

function Pill({ children, tone = "default" }: { children: React.ReactNode; tone?: "default" | "good" | "warn" | "bad" }) {
  return <span className={`pill ${tone}`}>{children}</span>;
}

function AssetAudio({ asset }: { asset: AssetSummary }) {
  return <audio className="miniAudio" controls preload="none" src={fileUrl(asset.previewUrl)} />;
}

function ProjectList({
  projects,
  selectedId,
  onSelect
}: {
  projects: ProjectSummary[];
  selectedId?: string;
  onSelect: (id: string) => void;
}) {
  return (
    <aside className="projectRail">
      <div className="railHeader">
        <span>Projects</span>
        <Pill tone="good">Local only</Pill>
      </div>
      <div className="projectList">
        {projects.map((project) => (
          <button
            key={project.id}
            className={`projectButton ${selectedId === project.id ? "selected" : ""}`}
            onClick={() => onSelect(project.id)}
          >
            <span className="projectName">{project.name}</span>
            <span className="projectMeta">
              {project.stage} · {Math.round(project.progress * 100)}%
            </span>
          </button>
        ))}
      </div>
    </aside>
  );
}

function HomePanel({
  onCreated
}: {
  onCreated: (project: ProjectDetail) => void;
}) {
  const [settings, setSettings] = useState<CreateProjectSettings>(defaultSettings);
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [recording, setRecording] = useState(false);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);

  const update = <K extends keyof CreateProjectSettings>(key: K, value: CreateProjectSettings[K]) => {
    setSettings((current) => ({ ...current, [key]: value }));
  };

  const submit = async (inputFile = file) => {
    if (!inputFile) {
      setError("Choose an audio file first.");
      return;
    }
    if (!settings.rightsAccepted) {
      setError("Accept the rights acknowledgement before processing.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const project = await createProject(inputFile, {
        ...settings,
        projectName: settings.projectName.trim() || inputFile.name.replace(/\.[^.]+$/, "")
      });
      onCreated(project);
    } catch (err) {
      setError(parseError(err));
    } finally {
      setBusy(false);
    }
  };

  const startCapture = async () => {
    setError(null);
    if (recording) {
      recorderRef.current?.stop();
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "audio/webm";
      const recorder = new MediaRecorder(stream, { mimeType });
      chunksRef.current = [];
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };
      recorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        const blob = new Blob(chunksRef.current, { type: mimeType });
        const captured = new File([blob], `kitsmith_capture_${Date.now()}.webm`, { type: mimeType });
        setFile(captured);
        update("projectName", `Captured Kit ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`);
        setRecording(false);
      };
      recorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch (err) {
      setError(`Capture unavailable: ${parseError(err)}`);
    }
  };

  return (
    <section className="homeGrid">
      <div
        className={`dropZone ${dragging ? "dragging" : ""}`}
        onDragEnter={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragOver={(event) => event.preventDefault()}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          const dropped = event.dataTransfer.files.item(0);
          if (dropped) {
            setFile(dropped);
            update("projectName", dropped.name.replace(/\.[^.]+$/, ""));
          }
        }}
      >
        <FileAudio size={34} />
        <div>
          <h2>New KitSmith analysis</h2>
          <p>Upload an authorized WAV, FLAC, MP3, M4A/AAC, OGG, or browser capture.</p>
        </div>
        <label className="fileButton">
          <Upload size={16} />
          <span>{file ? file.name : "Upload audio"}</span>
          <input
            type="file"
            accept=".wav,.flac,.mp3,.m4a,.aac,.ogg,.webm,audio/*"
            onChange={(event) => {
              const selected = event.target.files?.item(0);
              if (selected) {
                setFile(selected);
                update("projectName", selected.name.replace(/\.[^.]+$/, ""));
              }
            }}
          />
        </label>
        <button type="button" className={`captureButton ${recording ? "recording" : ""}`} onClick={startCapture}>
          {recording ? <Square size={16} /> : <Mic size={16} />}
          <span>{recording ? "Stop capture" : "Capture audio - Beta"}</span>
        </button>
      </div>

      <div className="settingsPanel">
        <label>
          <span>Project name</span>
          <input value={settings.projectName} onChange={(event) => update("projectName", event.target.value)} />
        </label>
        <div className="segmented">
          {(["fast", "quality", "ultra"] as QualityPreset[]).map((preset) => (
            <button
              key={preset}
              type="button"
              className={settings.qualityPreset === preset ? "active" : ""}
              onClick={() => update("qualityPreset", preset)}
            >
              {preset}
            </button>
          ))}
        </div>
        <label>
          <span>Output sample rate</span>
          <select value={settings.outputSampleRate} onChange={(event) => update("outputSampleRate", event.target.value as CreateProjectSettings["outputSampleRate"])}>
            <option value="source">Source</option>
            <option value="44100">44.1 kHz</option>
            <option value="48000">48 kHz</option>
          </select>
        </label>
        <label>
          <span>Local sample-library folder</span>
          <input
            placeholder="Optional absolute Windows path"
            value={settings.sampleLibraryPath || ""}
            onChange={(event) => update("sampleLibraryPath", event.target.value)}
          />
        </label>
        <label className="checkRow">
          <input
            type="checkbox"
            checked={settings.includeHiddenVocalStem}
            onChange={(event) => update("includeHiddenVocalStem", event.target.checked)}
          />
          <span>Keep hidden vocal stem inside project</span>
        </label>
        <label className="checkRow">
          <input
            type="checkbox"
            checked={settings.exportVocalStem}
            onChange={(event) => update("exportVocalStem", event.target.checked)}
          />
          <span>Export vocals in a separate optional folder</span>
        </label>
        <label className="rightsBox">
          <input
            type="checkbox"
            checked={settings.rightsAccepted}
            onChange={(event) => update("rightsAccepted", event.target.checked)}
          />
          <span>
            I own this audio or have permission to analyze it. I understand extracted sounds may retain elements of the
            original recording and should not be redistributed without the necessary rights.
          </span>
        </label>
        {error ? (
          <div className="inlineError">
            <AlertTriangle size={16} />
            <span>{error}</span>
          </div>
        ) : null}
        <button className="primaryAction" disabled={busy || !file} onClick={() => submit()}>
          {busy ? <RefreshCw size={17} className="spin" /> : <Scissors size={17} />}
          <span>{busy ? "Creating project" : "Create sound kit"}</span>
        </button>
      </div>
    </section>
  );
}

function ProcessingPanel({ project, onRefresh }: { project: ProjectDetail; onRefresh: () => void }) {
  const latest = project.jobEvents[project.jobEvents.length - 1];
  const running = project.status === "running" || project.status === "queued";
  return (
    <section className="processingPanel">
      <div className="progressHeader">
        <div>
          <span className="eyebrow">Processing</span>
          <h2>{project.stage}</h2>
          <p>{latest?.message || "Waiting for worker status."}</p>
        </div>
        <div className="progressNumber">{Math.round(project.progress * 100)}%</div>
      </div>
      <div className="progressTrack">
        <motion.span initial={false} animate={{ width: `${Math.max(2, project.progress * 100)}%` }} />
      </div>
      <div className="statusStrip">
        <span>
          <Activity size={15} /> {latest?.device?.toUpperCase() || "CPU"}
        </span>
        <span>
          <Gauge size={15} /> {latest?.activeModel || "waiting"}
        </span>
        <span>
          <HardDrive size={15} /> RAM {latest?.ramMb || 0} MB
        </span>
        <span>Elapsed {formatTime(latest?.elapsedSeconds || 0)}</span>
      </div>
      <div className="actionRow">
        {running ? (
          <button className="dangerButton" onClick={async () => { await cancelProject(project.id); onRefresh(); }}>
            <X size={16} /> Cancel
          </button>
        ) : project.status === "failed" || project.status === "cancelled" ? (
          <button className="secondaryButton" onClick={async () => { await startProject(project.id); onRefresh(); }}>
            <RefreshCw size={16} /> Retry
          </button>
        ) : null}
        <button className="secondaryButton" onClick={onRefresh}>
          <RefreshCw size={16} /> Refresh
        </button>
      </div>
      {project.error ? (
        <div className="inlineError">
          <AlertTriangle size={16} />
          <span>{project.error}</span>
        </div>
      ) : null}
      <div className="eventLog">
        {project.jobEvents.slice(-8).map((event) => (
          <div key={`${event.createdAt}-${event.stage}`}>
            <span>{new Date(event.createdAt).toLocaleTimeString()}</span>
            <strong>{event.stage}</strong>
            <em>{event.message}</em>
          </div>
        ))}
      </div>
    </section>
  );
}

function Overview({ project, manifest }: { project: ProjectDetail; manifest: Record<string, unknown> }) {
  const analysis = project.analysis;
  const waveforms = project.waveforms || (manifest.waveforms as { original?: { peaks?: number[] } } | undefined);
  if (!analysis) return <EmptyState title="Analysis pending" />;
  return (
    <section className="overviewGrid">
      <div className="widePanel">
        <div className="panelHeader">
          <h2>Original waveform</h2>
          <Pill>{formatTime(analysis.duration)}</Pill>
        </div>
        <Waveform peaks={waveforms?.original?.peaks} active />
      </div>
      <Metric label="BPM" value={analysis.bpm.toString()} detail={confidenceLabel(analysis.bpmConfidence)} />
      <Metric label="Key" value={analysis.key} detail={confidenceLabel(analysis.keyConfidence)} />
      <Metric label="Time" value={analysis.timeSignature} detail={confidenceLabel(analysis.timeSignatureConfidence)} />
      <Metric label="Residual" value={`${analysis.residualDb} dB`} detail="mixture" />
      <div className="widePanel">
        <div className="panelHeader">
          <h2>Sections</h2>
          <Pill>{analysis.sections.length} regions</Pill>
        </div>
        <div className="sectionTimeline">
          {analysis.sections.map((section) => (
            <div key={section.id} style={{ flexGrow: Math.max(1, section.end - section.start) }}>
              <span>{section.label}</span>
              <small>{formatTime(section.start)} - {formatTime(section.end)}</small>
            </div>
          ))}
        </div>
      </div>
      <div className="widePanel warnings">
        {analysis.warnings.map((warning) => (
          <p key={warning}>
            <AlertTriangle size={15} /> {warning}
          </p>
        ))}
      </div>
    </section>
  );
}

function Metric({ label, value, detail }: { label: string; value: string; detail: string }) {
  return (
    <div className="metric">
      <span>{label}</span>
      <strong>{value}</strong>
      <em>{detail}</em>
    </div>
  );
}

function AssetGrid({ assets, empty }: { assets: AssetSummary[]; empty: string }) {
  if (!assets.length) return <EmptyState title={empty} />;
  return (
    <div className="assetGrid">
      {assets.map((asset) => (
        <article className="assetCard" key={asset.id}>
          <div className="assetTop">
            <span>{asset.category.replaceAll("_", " ")}</span>
            <Pill tone={(asset.confidence || 0) > 0.65 ? "good" : "warn"}>{confidenceLabel(asset.confidence)}</Pill>
          </div>
          <h3>{asset.name}</h3>
          <p>
            {asset.label} · {asset.sourceStem || "generated"} · {asset.sourceTime != null ? formatTime(asset.sourceTime) : "n/a"}
          </p>
          {asset.previewUrl && asset.kind !== "midi" ? <AssetAudio asset={asset} /> : null}
          {asset.downloadUrl ? (
            <a className="downloadLink" href={fileUrl(asset.downloadUrl)}>
              <Download size={15} /> Download
            </a>
          ) : null}
        </article>
      ))}
    </div>
  );
}

function Stems({ project, manifest }: { project: ProjectDetail; manifest: Record<string, unknown> }) {
  const stems = project.assets.filter((asset) => asset.kind === "stem" && asset.category !== "vocals");
  const vocal = project.assets.find((asset) => asset.kind === "stem" && asset.category === "vocals");
  const waveforms = (project.waveforms || (manifest.waveforms as { stems?: Record<string, { peaks?: number[] }> } | undefined))?.stems || {};
  return (
    <div className="stemStack">
      {stems.map((stem) => (
        <article className="stemLane" key={stem.id}>
          <div>
            <h3>{stem.category}</h3>
            <p>{stem.metadata.qualityNote as string}</p>
          </div>
          <Waveform peaks={waveforms[stem.category]?.peaks} />
          <AssetAudio asset={stem} />
          <Pill tone={(stem.confidence || 0) > 0.6 ? "good" : "warn"}>{confidenceLabel(stem.confidence)}</Pill>
        </article>
      ))}
      {vocal ? (
        <details className="vocalDetails">
          <summary>Hidden vocal estimate</summary>
          <article className="stemLane">
            <div>
              <h3>vocals</h3>
              <p>Hidden by default and excluded from exports unless enabled.</p>
            </div>
            <Waveform peaks={waveforms.vocals?.peaks} />
            <AssetAudio asset={vocal} />
          </article>
        </details>
      ) : null}
    </div>
  );
}

function Recreate({ project }: { project: ProjectDetail }) {
  if (!project.recipes.length) return <EmptyState title="No recreation recipes were generated" />;
  return (
    <div className="recipeList">
      {project.recipes.map((recipe) => (
        <article className="recipe" key={recipe.assetId}>
          <div className="assetTop">
            <h3>{recipe.title}</h3>
            <Pill>{confidenceLabel(recipe.confidence)}</Pill>
          </div>
          <div className="recipeColumns">
            <div>
              <h4>Evidence</h4>
              {recipe.evidence.map((item) => <p key={item}>{item}</p>)}
            </div>
            <div>
              <h4>Sequence</h4>
              {recipe.steps.map((step) => <p key={step}>{step}</p>)}
            </div>
          </div>
          <AssetGrid assets={recipe.variants} empty="No variants" />
        </article>
      ))}
    </div>
  );
}

function Matches({ project }: { project: ProjectDetail }) {
  if (!project.sampleMatches.length) return <EmptyState title="No local sample matches indexed" />;
  return (
    <div className="matchTable">
      {project.sampleMatches.map((match, index) => (
        <div key={`${match.assetId}-${index}`}>
          <span>{match.libraryPath}</span>
          <strong>{Math.round(match.similarity * 100)}%</strong>
          <em>{match.durationDifferenceSeconds?.toFixed(2)}s duration delta</em>
        </div>
      ))}
    </div>
  );
}

function ExportPanel({ project }: { project: ProjectDetail }) {
  const zipUrl = fileUrl(project.exportZipPath || undefined);
  return (
    <section className="exportPanel">
      <Archive size={32} />
      <div>
        <h2>{project.status === "completed" ? "Export ready" : "Export pending"}</h2>
        <p>Vocals are excluded by default. Reports include rights labels, manifest metadata, confidence, and limitations.</p>
      </div>
      {zipUrl ? (
        <a className="primaryAction anchor" href={zipUrl}>
          <Download size={17} /> Download ZIP
        </a>
      ) : (
        <Pill tone="warn">Waiting for completion</Pill>
      )}
    </section>
  );
}

function DiagnosticsPanel({ diagnostics }: { diagnostics?: Diagnostics }) {
  if (!diagnostics) return <EmptyState title="Diagnostics loading" />;
  return (
    <section className="diagnosticGrid">
      <Metric label="Worker" value={diagnostics.workerVersion} detail={diagnostics.pythonVersion} />
      <Metric label="CUDA" value={diagnostics.cudaAvailable ? "Available" : "Unavailable"} detail={diagnostics.cudaDeviceName || "PyTorch not active"} />
      <Metric label="Projects" value={formatBytes(diagnostics.projectStorageBytes)} detail="local storage" />
      <Metric label="Models" value={formatBytes(diagnostics.modelCacheBytes)} detail="cache" />
      <div className="widePanel">
        <h2>Providers</h2>
        {diagnostics.providers.map((provider) => (
          <div className="providerRow" key={provider.id}>
            <strong>{provider.displayName}</strong>
            <Pill tone={provider.available ? "good" : "warn"}>{provider.device}</Pill>
            <span>{provider.notes.join(" ")}</span>
          </div>
        ))}
      </div>
      <div className="widePanel">
        <h2>FFmpeg</h2>
        <p>{diagnostics.ffmpegVersion}</p>
        <p>{diagnostics.ffprobeVersion}</p>
      </div>
    </section>
  );
}

function EmptyState({ title }: { title: string }) {
  return (
    <div className="emptyState">
      <AudioLines size={26} />
      <span>{title}</span>
    </div>
  );
}

export function App() {
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [selected, setSelected] = useState<ProjectDetail | null>(null);
  const [manifest, setManifest] = useState<Record<string, unknown>>({});
  const [diagnostics, setDiagnostics] = useState<Diagnostics>();
  const [tab, setTab] = useState<TabId>("overview");
  const [loadError, setLoadError] = useState<string | null>(null);

  const refreshProjects = useCallback(async () => {
    try {
      setProjects(await listProjects());
      setDiagnostics(await getDiagnostics());
    } catch (err) {
      setLoadError(parseError(err));
    }
  }, []);

  const refreshSelected = useCallback(async () => {
    if (!selected) return;
    const detail = await getProject(selected.id);
    setSelected(detail);
    setManifest(await getManifest(selected.id));
  }, [selected]);

  useEffect(() => {
    refreshProjects();
  }, [refreshProjects]);

  useEffect(() => {
    if (!selected) return;
    const shouldPoll = selected.status === "running" || selected.status === "queued" || selected.status === "created";
    if (!shouldPoll) return;
    const timer = window.setInterval(() => {
      refreshSelected().catch((err) => setLoadError(parseError(err)));
    }, 1200);
    return () => window.clearInterval(timer);
  }, [refreshSelected, selected]);

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "e") {
        setTab("export");
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, []);

  const running = selected && ["created", "queued", "running", "failed", "cancelled"].includes(selected.status) && selected.status !== "completed";
  const oneShots = useMemo(() => selected?.assets.filter((asset) => asset.kind === "one_shot") || [], [selected]);
  const loops = useMemo(() => selected?.assets.filter((asset) => asset.kind === "loop") || [], [selected]);
  const midi = useMemo(() => selected?.assets.filter((asset) => asset.kind === "midi") || [], [selected]);

  const renderTab = () => {
    if (!selected) return <HomePanel onCreated={(project) => { setSelected(project); setTab("overview"); refreshProjects(); }} />;
    if (running) return <ProcessingPanel project={selected} onRefresh={() => refreshSelected()} />;
    if (tab === "overview") return <Overview project={selected} manifest={manifest} />;
    if (tab === "stems") return <Stems project={selected} manifest={manifest} />;
    if (tab === "oneshots") return <AssetGrid assets={oneShots} empty="No one-shots extracted" />;
    if (tab === "loops") return <AssetGrid assets={loops} empty="No loops created" />;
    if (tab === "midi") return <AssetGrid assets={midi} empty="No confident MIDI estimates" />;
    if (tab === "recreate") return <Recreate project={selected} />;
    if (tab === "matches") return <Matches project={selected} />;
    if (tab === "export") return <ExportPanel project={selected} />;
    return <DiagnosticsPanel diagnostics={diagnostics} />;
  };

  return (
    <main className="shell">
      <ProjectList
        projects={projects}
        selectedId={selected?.id}
        onSelect={async (id) => {
          const detail = await getProject(id);
          setSelected(detail);
          setManifest(await getManifest(id));
          setTab("overview");
        }}
      />
      <section className="workspace">
        <header className="topBar">
          <div>
            <h1>KitSmith</h1>
            <p>{selected ? selected.name : "Local producer sound-kit extraction"}</p>
          </div>
          <div className="topActions">
            <button className="iconButton" title="New project" onClick={() => { setSelected(null); setTab("overview"); }}>
              <Upload size={17} />
            </button>
            <button className="iconButton" title="Refresh" onClick={() => { refreshProjects(); refreshSelected(); }}>
              <RefreshCw size={17} />
            </button>
            <button className="iconButton" title="Diagnostics" onClick={() => setTab("diagnostics")}>
              <Settings size={17} />
            </button>
          </div>
        </header>
        {selected && !running ? (
          <nav className="tabs">
            {tabs.map((item) => (
              <button key={item.id} className={tab === item.id ? "active" : ""} onClick={() => setTab(item.id)}>
                {item.label}
              </button>
            ))}
          </nav>
        ) : null}
        {loadError ? (
          <div className="inlineError">
            <AlertTriangle size={16} />
            <span>{loadError}</span>
            <button onClick={() => setLoadError(null)}>
              <X size={14} />
            </button>
          </div>
        ) : null}
        <AnimatePresence mode="wait">
          <motion.div
            key={`${selected?.id || "home"}-${running ? "processing" : tab}`}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.16 }}
            className="content"
          >
            {renderTab()}
          </motion.div>
        </AnimatePresence>
      </section>
    </main>
  );
}
