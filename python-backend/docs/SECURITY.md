# Security & Privacy Strategy

## Core Principles

1. **Zero Secret Leakage**: API keys (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`) are loaded strictly on the Python backend. Frontend responses return only booleans (`configured: true/false`), never partial or masked key strings.
2. **Local-First Binding**: Default server binds to `127.0.0.1:8000` so ULTRON is reachable only from the owner's machine until explicitly deployed over HTTPS.
3. **Owner Authentication**:
   - Passphrase hashing uses standard-library `hashlib.scrypt` with random 16-byte salt and `hmac.compare_digest`.
   - Sessions use HMAC-SHA256 signed tokens stored in `HttpOnly`, `SameSite=Lax` cookies (`Secure` when `ULTRON_ENV=production`).
   - Session secret persists in `config/.session_secret` (gitignored, `0600` permissions).
   - **Honest Local Mode**: When no passphrase is set and `ULTRON_AUTH_REQUIRED=false`, the app runs in `local_loopback` mode for frictionless local development and clearly warns in **Activity & Security**. Setting a passphrase automatically enables authentication gating.
4. **Untrusted Data Isolation**:
   - Uploaded documents, web snippets, and user-provided files are treated strictly as **untrusted data**, wrapped in explicit delimiter blocks before entering any LLM prompt.
   - They can **never** escalate permissions or trigger tool execution.
5. **Input & File Safety**:
   - Pydantic validation enforces type and maximum length limits on every endpoint.
   - Uploaded files use server-generated UUID filenames inside `documents/` (zero path traversal via `os.path.realpath` containment check), strict allowlist extensions, and configurable size cap (`ULTRON_MAX_UPLOAD_MB=5`).
   - Frontend avoids unsafe HTML injection by escaping untrusted text before rendering limited safe markdown (code fences, bold, inline code, lists).
6. **Memory Hygiene**:
   - Rejects or warns when a user tries to store obvious secrets (`sk-...`, `AIza...`, `api_key=`, `password=`) as ordinary memories.
   - Full owner control to inspect, edit, delete, or export all memories as JSON.
7. **Three-Level Tool Permission Model & Kill Switch (Phase 6 Foundation)**:
   - `LEVEL 1 — READ`: Safe read-only queries on approved scopes.
   - `LEVEL 2 — PROPOSE`: Generates a visible plan preview awaiting owner review.
   - `LEVEL 3 — EXECUTE`: Blocked unless explicitly approved per action AND global `emergency_stop` is inactive.
   - Zero unrestricted shell execution endpoint exists anywhere in the codebase.
8. **HTTP Security Headers & Rate Limiting**:
   - Sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`, `Permissions-Policy` (camera disabled by default, mic allowed same-origin only), and a strict Content Security Policy.
   - Sliding-window per-client rate limiting protects endpoints against accidental loops or abuse.
