// Lightweight zero-dependency Node.js static server for PROJECT ULTRON (Cloud Run & local).
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PORT = Number(process.env.PORT || 8080);
const HOST = process.env.K_SERVICE ? "0.0.0.0" : "127.0.0.1";

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".ico": "image/x-icon",
};

const PUBLIC_FILES = new Map([
  ["/", path.join(__dirname, "public", "index.html")],
  ["/index.html", path.join(__dirname, "public", "index.html")],
  ["/firebase-applet-config.json", path.join(__dirname, "firebase-applet-config.json")],
  ["/app.js", path.join(__dirname, "public", "app.js")],
]);

const server = http.createServer((req, res) => {
  const urlPath = (req.url || "/").split("?")[0];

  if (urlPath === "/api/health") {
    res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
    res.end(JSON.stringify({ status: "online", assistant: "ULTRON" }));
    return;
  }

  // Only allow explicit public files (never expose firestore.rules, .firebaserc, server.js, or ultron/)
  let filePath = PUBLIC_FILES.get(urlPath);
  if (!filePath && !urlPath.includes("..")) {
    const candidate = path.resolve(__dirname, "public", urlPath.replace(/^\/+/, ""));
    const publicRoot = path.resolve(__dirname, "public");
    if (candidate.startsWith(publicRoot + path.sep) && fs.existsSync(candidate) && fs.statSync(candidate).isFile()) {
      filePath = candidate;
    }
  }
  if (!filePath) {
    filePath = PUBLIC_FILES.get("/");
  }

  try {
    const ext = path.extname(filePath);
    const body = fs.readFileSync(filePath);
    res.writeHead(200, {
      "Content-Type": MIME[ext] || "application/octet-stream",
      "X-Content-Type-Options": "nosniff",
      "X-Frame-Options": "DENY",
      "Referrer-Policy": "same-origin",
      "Permissions-Policy": "camera=(), microphone=(self), geolocation=()",
      "Cache-Control": ext === ".html" ? "no-cache" : "public, max-age=300",
    });
    res.end(body);
  } catch {
    res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Not found");
  }
});

server.listen(PORT, HOST, () => {
  console.log(`ULTRON ONLINE — http://localhost:${PORT}`);
});
