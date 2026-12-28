/**
 * Lightweight typed fetch wrapper for ULTRON FastAPI backend.
 * Uses HttpOnly cookie sessions; never stores API keys or tokens in localStorage.
 */

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function request(path, options = {}) {
  const opts = {
    credentials: "same-origin",
    headers: {
      ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(options.headers || {}),
    },
    ...options,
  };
  if (opts.body && !(opts.body instanceof FormData) && typeof opts.body !== "string") {
    opts.body = JSON.stringify(opts.body);
  }
  const resp = await fetch(path, opts);
  let data = null;
  const ct = resp.headers.get("content-type") || "";
  if (ct.includes("application/json")) {
    data = await resp.json().catch(() => null);
  }
  if (!resp.ok) {
    const detail = data?.detail || `Request failed (${resp.status})`;
    throw new ApiError(detail, resp.status);
  }
  return data;
}

export const api = {
  get: (path, extra = {}) => request(path, { method: "GET", ...extra }),
  post: (path, body, extra = {}) => request(path, { method: "POST", body, ...extra }),
  put: (path, body, extra = {}) => request(path, { method: "PUT", body, ...extra }),
  patch: (path, body, extra = {}) => request(path, { method: "PATCH", body, ...extra }),
  del: (path, extra = {}) => request(path, { method: "DELETE", ...extra }),
  upload: (path, formData, extra = {}) => request(path, { method: "POST", body: formData, ...extra }),
};
