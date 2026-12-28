# PROJECT ULTRON — System Architecture

> *"More than an assistant. An intelligent system built around its owner."*

## 1. Specification & Hardware Analysis

| Aspect | Finding | Architectural Decision |
| --- | --- | --- |
| **Owner Laptop** | Micromax Canvas Lapbook L1160 (~2 GB RAM, ~30 GB storage) | Avoid local LLMs, Electron, heavy 3D engines (Three.js), Node/webpack toolchains, or local vector DB servers (Chroma/FAISS). Target < 50 MB backend RSS and fast browser startup. |
| **Dev VM** | Linux x86_64, Python 3.12.16, 4 vCPU, 15 GiB RAM, SQLite 3.45.1 | Built and tested on devbox; **runtime design remains constrained for 2 GB RAM laptops**. |
| **Visual Identity** | Irregular, non-circular organic molten red-orange plasma core | Procedural **Canvas 2D** harmonic/simplex-noise contour engine with subsurface radial glow, filament tendrils, `screen`/`lighter` blending, and a **Low-Performance Mode** toggle. |
| **Reference Image Note** | Master prompt referenced a supplied visual reference image, but **no image was attached** in the session. | Core follows every written requirement in Section 4 (irregular asymmetrical living plasma, zero circular reactor/sphere tropes). Can be tuned further once the owner uploads a reference. |
| **Cloud AI Keys** | None configured in the session environment (`unset`). | Build **real** backend REST adapters for Gemini, OpenAI, and Anthropic using Python stdlib `urllib` (zero heavy SDK bloat) plus a **clearly labeled Offline Core** so Phase 1 works honestly out of the box. |

## 2. Module Diagram

```mermaid
flowchart LR
    UI["Frontend (HTML/CSS/Vanilla JS + Canvas 2D Plasma + Web Audio API)"]
    API["FastAPI Backend (backend/)"]
    SEC["Security Layer (security/: scrypt, HMAC session, rate limit, sanitizer)"]
    AI["AI Orchestrator (ai/: Router + Prompt Builder + Adapters)"]
    MEM["3-Layer Memory (memory/: Short-Term, Long-Term, Knowledge Base)"]
    VOICE["Voice Profiles (voice/: Professional & Command)"]
    TOOLS["Tool Guard (tools/: READ / PROPOSE / EXECUTE + Emergency Stop)"]
    DB[("SQLite WAL (database/ultron.db)")]
    CLOUD["Cloud LLMs (Gemini / OpenAI / Anthropic)"]

    UI <-->|"JSON + Cookie Session"| API
    API --> SEC
    API --> AI
    API --> MEM
    API --> VOICE
    API --> TOOLS
    AI --> MEM
    AI --> DB
    AI -.->|"Server-side API keys only"| CLOUD
    MEM --> DB
    TOOLS --> DB
```

## 3. Folder Structure

- `frontend/` — Semantic HTML5 SPA, Vanilla CSS design tokens, Canvas 2D plasma engine (`plasma.js`), Web Audio API analyser & 2-voice manager (`audio.js`), XSS-safe DOM rendering (`ui.js`).
- `backend/` — FastAPI server, Pydantic schemas, modular route handlers (`auth`, `chat`, `models`, `memory`, `projects`, `tasks`, `documents`, `system`).
- `ai/` — Provider-agnostic orchestrator, task-based model router, multilingual owner-aware prompt builder, honest offline fallback (`local_core.py`), and REST adapters (`gemini.py`, `openai_provider.py`, `anthropic_provider.py`).
- `memory/` — Seeded Aditya Rajendra Bhakari profile & 3 projects (`seed_profile.py`), relevance-ranked retrieval (`service.py`), conflict detection.
- `voice/` — Persisted `professional` and `command` voice configurations and speed/volume bounds.
- `tools/` — Phase 6 foundation: three permission levels (`READ`, `PROPOSE`, `EXECUTE`), confirmation gates, audit trail, emergency `STOP TOOLS` kill switch.
- `security/` — `scrypt` password hashing, HMAC-SHA256 sessions, sliding-window rate limiter, path-traversal sanitizer, untrusted-data framing.
- `database/` — SQLite connection manager with WAL mode, foreign keys, schema creation, and indexes.
- `documents/` — Sandboxed local upload store (strict UUID filenames, size limits, extension allowlist).
- `config/` — Zero-dependency `.env` loader and hardware-aware defaults.
- `tests/` — Automated `pytest` coverage for API, memory, security, routing, and honest provider reporting.
- `docs/` — Architecture, API/cost guide, security model, roadmap, testing guide.

## 4. Database Strategy & PostgreSQL Upgrade Path

Phase 1 uses **SQLite 3** in `WAL` mode (`foreign_keys = ON`, `busy_timeout = 5000`), requiring zero separate database daemon (ideal for 2 GB RAM).

Upgrade path to **PostgreSQL** (when moving to cloud or larger multi-device storage):
1. All queries are isolated inside `database/db.py` and service modules using parameterized SQL.
2. Replace `sqlite3` placeholder syntax (`?`) with SQLAlchemy Core or `psycopg` (`%s`) and swap `AUTOINCREMENT` / `TEXT` timestamps for `SERIAL`/`BIGSERIAL` and `TIMESTAMPTZ`.
3. Optionally enable `pgvector` for semantic embedding retrieval once documents grow beyond lightweight lexical/TF-weighted retrieval.

## 5. Why No Heavyweight Dependencies?

- **No Three.js / WebGL bloat**: Canvas 2D renders smoothly on older Intel Atom/Celeron GPUs inside the Micromax L1160 and degrades cleanly in Low-Performance Mode.
- **No `openai` / `anthropic` / `google-genai` SDK wheels**: Calling official HTTPS REST endpoints with Python's built-in `urllib.request` saves ~100–250 MB of disk and tens of MB of RAM while keeping full error visibility, timeouts, and token parsing.
- **No ChromaDB / sentence-transformers**: PyTorch + embedding models exceed 2 GB RAM. TF-weighted keyword + tag + category scoring retrieves only the top `N` relevant memories per request with near-zero RAM overhead.
