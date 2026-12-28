// Lightweight zero-dependency Node.js server for PROJECT ULTRON (Cloud Run & local).
// Includes a server-side /api/chat proxy (activates automatically when GEMINI_API_KEY
// is mounted via Secret Manager on an upgraded project or local .env).
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PORT = Number(process.env.PORT || 8080);
const HOST = process.env.K_SERVICE ? "0.0.0.0" : "127.0.0.1";
const SERVER_GEMINI_KEY = (process.env.GEMINI_API_KEY || process.env.GOOGLE_API_KEY || "").trim();
const DEFAULT_MODEL = (process.env.GEMINI_DEFAULT_MODEL || "gemini-2.5-flash").trim();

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

const ALLOWED_MODELS = new Set(["gemini-2.5-flash", "gemini-2.0-flash", "gemini-2.5-pro"]);
const RATE_WINDOW_MS = 60_000;
const RATE_MAX_REQ = 30;
const rateBuckets = new Map();

function checkRateLimit(req) {
  const ip = String(req.headers["x-forwarded-for"] || req.socket.remoteAddress || "local").split(",")[0].trim();
  const now = Date.now();
  const entry = rateBuckets.get(ip);
  if (!entry || now - entry.start > RATE_WINDOW_MS) {
    rateBuckets.set(ip, { start: now, count: 1 });
    return true;
  }
  if (entry.count >= RATE_MAX_REQ) return false;
  entry.count += 1;
  return true;
}

function readJsonBody(req, maxBytes = 128 * 1024) {
  return new Promise((resolve, reject) => {
    let size = 0;
    const chunks = [];
    req.on("data", (chunk) => {
      size += chunk.length;
      if (size > maxBytes) {
        reject(new Error("Payload too large"));
        req.destroy();
        return;
      }
      chunks.push(chunk);
    });
    req.on("end", () => {
      try {
        resolve(JSON.parse(Buffer.concat(chunks).toString("utf-8") || "{}"));
      } catch {
        reject(new Error("Invalid JSON body"));
      }
    });
    req.on("error", reject);
  });
}

function sendJson(res, status, obj) {
  res.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
    "X-Content-Type-Options": "nosniff",
  });
  res.end(JSON.stringify(obj));
}

async function callGeminiWithHeader(apiKey, model, payload) {
  // Always send via x-goog-api-key header (required for modern AQ.* keys; avoids HTTP 400).
  const safeModel = ALLOWED_MODELS.has(model) ? model : DEFAULT_MODEL;
  const endpoints = [
    `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(safeModel)}:generateContent`,
    `https://aiplatform.googleapis.com/v1beta1/publishers/google/models/${encodeURIComponent(safeModel)}:generateContent`,
  ];
  let lastErr = "Gemini call failed";
  for (const url of endpoints) {
    const resp = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "x-goog-api-key": apiKey,
      },
      body: JSON.stringify(payload),
    });
    const text = await resp.text();
    if (resp.ok) {
      return { data: JSON.parse(text), model: safeModel, host: url.includes("aiplatform") ? "vertex" : "aistudio" };
    }
    lastErr = `HTTP ${resp.status}: ${text.slice(0, 260)}`;
    if (resp.status !== 401 && resp.status !== 403 && resp.status !== 404) {
      break;
    }
  }
  throw new Error(lastErr);
}

const server = http.createServer(async (req, res) => {
  const urlPath = (req.url || "/").split("?")[0];

  if (urlPath === "/api/health") {
    return sendJson(res, 200, { status: "online", assistant: "ULTRON" });
  }

  if (urlPath === "/api/chat/status" && req.method === "GET") {
    return sendJson(res, 200, {
      configured: Boolean(SERVER_GEMINI_KEY),
      provider: SERVER_GEMINI_KEY ? "gemini" : "none",
      defaultModel: DEFAULT_MODEL,
    });
  }

  if (urlPath === "/api/chat/test" && req.method === "POST") {
    if (!SERVER_GEMINI_KEY) {
      return sendJson(res, 503, {
        ok: false,
        detail: "Server-side GEMINI_API_KEY is not configured. Use a RAM-only key in AI Models or upgrade to mount a Secret Manager key.",
      });
    }
    if (!checkRateLimit(req)) {
      return sendJson(res, 429, { ok: false, detail: "Rate limit exceeded. Try again in a minute." });
    }
    try {
      const body = await readJsonBody(req);
      const t0 = Date.now();
      const result = await callGeminiWithHeader(SERVER_GEMINI_KEY, String(body.model || DEFAULT_MODEL), {
        contents: [{ role: "user", parts: [{ text: "Reply strictly with: OK" }] }],
        generationConfig: { temperature: 0, maxOutputTokens: 8 },
      });
      return sendJson(res, 200, {
        ok: true,
        provider: "gemini",
        model: result.model,
        host: result.host,
        latencyMs: Date.now() - t0,
      });
    } catch (err) {
      return sendJson(res, 502, { ok: false, detail: err instanceof Error ? err.message : String(err) });
    }
  }

  if (urlPath === "/api/chat" && req.method === "POST") {
    // Security note: Before mounting a production GEMINI_API_KEY via Secret Manager on a public
    // Cloud Run URL, add owner Firebase ID-token verification here so external callers cannot use quota.
    if (!SERVER_GEMINI_KEY) {
      return sendJson(res, 503, {
        detail: "Server-side GEMINI_API_KEY is not configured. Connect a key in AI Models or mount it via Secret Manager.",
      });
    }
    if (!checkRateLimit(req)) {
      return sendJson(res, 429, { detail: "Rate limit exceeded. Please wait a minute." });
    }
    try {
      const body = await readJsonBody(req);
      const messages = Array.isArray(body.messages) ? body.messages.slice(-16) : [];
      if (!messages.length) return sendJson(res, 400, { detail: "messages array is required." });
      const contents = messages.map((m) => ({
        role: m.role === "assistant" ? "model" : "user",
        parts: [{ text: String(m.content || "").slice(0, 12000) }],
      }));
      const sysPrompt = String(body.systemPrompt || "You are ULTRON, a helpful personal AI assistant.").slice(0, 8000);
      const t0 = Date.now();
      const result = await callGeminiWithHeader(SERVER_GEMINI_KEY, String(body.model || DEFAULT_MODEL), {
        systemInstruction: { parts: [{ text: sysPrompt }] },
        contents,
        generationConfig: { temperature: 0.6, maxOutputTokens: 1400 },
      });
      const replyText = (result.data.candidates?.[0]?.content?.parts || [])
        .map((p) => p.text || "")
        .join("")
        .trim();
      return sendJson(res, 200, {
        text: replyText || "(Empty response)",
        provider: "gemini",
        model: result.model,
        host: result.host,
        latencyMs: Date.now() - t0,
      });
    } catch (err) {
      return sendJson(res, 502, { detail: err instanceof Error ? err.message : String(err) });
    }
  }

  // Only allow explicit public files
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
