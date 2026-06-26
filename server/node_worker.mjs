import express from "express";
import multer from "multer";
import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(__dirname, "..");
const python = path.join(root, ".venv", "Scripts", "python.exe");
const upload = multer({ dest: path.join(os.tmpdir(), "kitsmith_uploads") });
const app = express();
const running = new Map();

app.use(express.json({ limit: "2mb" }));
app.use((req, res, next) => {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET,POST,OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  if (req.method === "OPTIONS") {
    res.status(204).end();
    return;
  }
  next();
});

function py(args, options = {}) {
  const result = spawnSync(python, ["-m", "kitsmith_worker.cli", ...args], {
    cwd: root,
    encoding: "utf8",
    windowsHide: true,
    maxBuffer: 32 * 1024 * 1024,
    ...options
  });
  if (result.status !== 0) {
    throw new Error((result.stderr || result.stdout || "Python command failed").trim());
  }
  return result.stdout;
}

function pyJson(args) {
  const text = py(args);
  return text ? JSON.parse(text) : {};
}

function spawnPipeline(projectId) {
  if (running.has(projectId) && !running.get(projectId).killed) return;
  pyJson(["start", projectId]);
  const child = spawn(python, ["-m", "kitsmith_worker.cli", "run", projectId], {
    cwd: root,
    windowsHide: true,
    stdio: ["ignore", "ignore", "ignore"]
  });
  running.set(projectId, child);
  child.on("exit", () => running.delete(projectId));
}

app.get("/health", (req, res) => {
  res.type("text/plain").send("ok 2026-06-kitsmith-v1 node-bridge");
});

app.get("/diagnostics", (req, res, next) => {
  try {
    res.json(pyJson(["diagnostics"]));
  } catch (error) {
    next(error);
  }
});

app.get("/projects", (req, res, next) => {
  try {
    res.json(pyJson(["list"]));
  } catch (error) {
    next(error);
  }
});

app.post("/projects", upload.single("file"), (req, res, next) => {
  try {
    if (!req.file) throw new Error("No audio file was uploaded.");
    const originalName = req.file.originalname || "upload.wav";
    const ext = path.extname(originalName) || ".wav";
    const tempPath = `${req.file.path}${ext}`;
    fs.renameSync(req.file.path, tempPath);
    const detail = pyJson(["create", "--input", tempPath, "--settings-json", req.body.settings]);
    if ((req.body.autostart || "true").toLowerCase() === "true") {
      res.once("finish", () => setTimeout(() => spawnPipeline(detail.id), 10));
    }
    res.json(detail);
  } catch (error) {
    next(error);
  }
});

app.get("/projects/:id", (req, res, next) => {
  try {
    res.json(pyJson(["detail", req.params.id]));
  } catch (error) {
    next(error);
  }
});

app.post("/projects/:id/start", (req, res, next) => {
  try {
    spawnPipeline(req.params.id);
    res.json({ status: "started" });
  } catch (error) {
    next(error);
  }
});

app.post("/projects/:id/cancel", (req, res, next) => {
  try {
    res.json(pyJson(["cancel", req.params.id]));
  } catch (error) {
    next(error);
  }
});

app.post("/projects/:id/export", (req, res, next) => {
  try {
    res.json(pyJson(["detail", req.params.id]));
  } catch (error) {
    next(error);
  }
});

app.get("/projects/:id/manifest", (req, res, next) => {
  try {
    res.json(pyJson(["manifest", req.params.id]));
  } catch (error) {
    next(error);
  }
});

app.get("/projects/:id/files/*", (req, res, next) => {
  try {
    const relative = req.params[0];
    const absolute = py(["file-path", req.params.id, relative]);
    res.sendFile(absolute, { headers: req.query.download === "1" ? { "Content-Disposition": `attachment; filename="${path.basename(absolute)}"` } : undefined });
  } catch (error) {
    next(error);
  }
});

app.use((error, req, res, next) => {
  res.status(500).json({ detail: error instanceof Error ? error.message : String(error) });
});

const port = Number(process.env.KITSMITH_WORKER_PORT || 8766);
app.listen(port, "127.0.0.1", () => {
  console.log(`KitSmith Node worker bridge listening on http://127.0.0.1:${port}`);
});
