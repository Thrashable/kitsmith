import { chromium } from "playwright";
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import process from "node:process";

const root = process.cwd();
const outputDir = path.join(root, "output", "screenshots");
fs.mkdirSync(outputDir, { recursive: true });
fs.mkdirSync(path.join(root, ".kitsmith", "logs"), { recursive: true });

const uiPort = Number(process.env.KITSMITH_E2E_UI_PORT || 5873);
const workerPort = Number(process.env.KITSMITH_E2E_WORKER_PORT || 8866);
const uiUrl = `http://127.0.0.1:${uiPort}`;
const workerUrl = `http://127.0.0.1:${workerPort}`;

function start(command, args, logName, env = {}) {
  const log = fs.createWriteStream(path.join(root, ".kitsmith", "logs", logName), { flags: "a" });
  const child = spawn(command, args, {
    cwd: root,
    env: { ...process.env, ...env },
    windowsHide: true,
    stdio: ["ignore", "pipe", "pipe"]
  });
  child.stdout.pipe(log);
  child.stderr.pipe(log);
  return child;
}

async function waitFor(url, timeoutMs = 30000) {
  const started = Date.now();
  while (Date.now() - started < timeoutMs) {
    try {
      const response = await fetch(url);
      if (response.ok) return;
    } catch {
      // keep polling
    }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error(`Timed out waiting for ${url}`);
}

const worker = start("node", ["server/node_worker.mjs"], "e2e-worker.log", {
  KITSMITH_WORKER_PORT: String(workerPort)
});
const ui = start("node", ["server/static_ui.mjs"], "e2e-ui.log", {
  KITSMITH_UI_PORT: String(uiPort),
  KITSMITH_WORKER_URL: workerUrl
});

try {
  await waitFor(`${workerUrl}/health`);
  await waitFor(`${uiUrl}/`);

  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });
  page.setDefaultTimeout(30000);
  await page.goto(uiUrl, { waitUntil: "domcontentloaded" });
  await page.getByTitle("New project").click();
  await page.locator("input[type=file]").setInputFiles(path.join(root, "tests", "fixtures", "kitsmith_synthetic_song.wav"));
  await page.getByLabel(/I own this audio/).check();
  await page.getByRole("button", { name: /Create sound kit/i }).click();

  for (let i = 0; i < 150; i += 1) {
    const workspace = await page.locator(".workspace").innerText();
    if (workspace.includes("Overview") && workspace.includes("Stems") && workspace.includes("Export")) {
      break;
    }
    if (workspace.includes("Failed") && !workspace.includes("Create sound kit")) {
      throw new Error(workspace);
    }
    await page.waitForTimeout(1000);
  }

  const body = await page.locator("body").innerText();
  if (!body.includes("Overview") || !body.includes("Stems") || !body.includes("Recreate")) {
    throw new Error("Results workspace did not render expected tabs.");
  }
  await page.screenshot({ path: path.join(outputDir, "e2e-results.png"), fullPage: true });

  await page.getByRole("button", { name: "Export" }).click();
  const link = page.getByRole("link", { name: /Download ZIP/i });
  await link.waitFor();
  const href = await link.getAttribute("href");
  if (!href || !href.includes("_KitSmith_Kit.zip")) {
    throw new Error(`Unexpected export link: ${href}`);
  }
  await page.screenshot({ path: path.join(outputDir, "e2e-export.png"), fullPage: true });
  await browser.close();
} finally {
  worker.kill();
  ui.kill();
}
