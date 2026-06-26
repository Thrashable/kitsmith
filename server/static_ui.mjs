import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(__dirname, "..");
const dist = path.join(root, "apps", "desktop", "dist");
const port = Number(process.env.KITSMITH_UI_PORT || 5173);
const workerUrl = process.env.KITSMITH_WORKER_URL || `http://127.0.0.1:${process.env.KITSMITH_WORKER_PORT || 8766}`;

const types = new Map([
  [".html", "text/html; charset=utf-8"],
  [".js", "application/javascript; charset=utf-8"],
  [".css", "text/css; charset=utf-8"],
  [".png", "image/png"],
  [".jpg", "image/jpeg"],
  [".jpeg", "image/jpeg"],
  [".svg", "image/svg+xml"],
  [".ico", "image/x-icon"]
]);

function safeFile(urlPath) {
  const parsed = decodeURIComponent((urlPath || "/").split("?")[0]);
  const relative = parsed === "/" ? "index.html" : parsed.replace(/^\/+/, "");
  const target = path.resolve(dist, relative);
  if (!target.startsWith(dist)) return null;
  if (fs.existsSync(target) && fs.statSync(target).isFile()) return target;
  return path.join(dist, "index.html");
}

const server = http.createServer((req, res) => {
  const target = safeFile(req.url);
  if (!target) {
    res.writeHead(400, { "Connection": "close" });
    res.end("Bad request");
    return;
  }
  fs.readFile(target, (error, body) => {
    if (error) {
      res.writeHead(404, { "Connection": "close" });
      res.end("Not found");
      return;
    }
    const contentType = types.get(path.extname(target).toLowerCase()) || "application/octet-stream";
    const responseBody = path.basename(target) === "index.html"
      ? Buffer.from(
        body
          .toString("utf8")
          .replace(
            "</head>",
            `  <script>window.__KITSMITH_WORKER_URL__=${JSON.stringify(workerUrl)};</script>\n  </head>`
          ),
        "utf8"
      )
      : body;
    res.writeHead(200, {
      "Content-Type": contentType,
      "Content-Length": responseBody.length,
      "Cache-Control": "no-store",
      "Connection": "close"
    });
    res.end(responseBody);
  });
});

server.keepAliveTimeout = 0;
server.headersTimeout = 5000;
server.listen(port, "127.0.0.1", () => {
  console.log(`KitSmith UI listening on http://127.0.0.1:${port}`);
});
