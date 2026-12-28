# PROJECT ULTRON — Phased Development Roadmap & Progress Log

## What Is Built in Version 1.0 (Phase 1 + Foundational Phase 2–4 Wiring)

Every button and screen in v1.0 is wired to real backend endpoints and SQLite storage — **zero dead buttons, zero fake integrations**.

### Delivered in This Build
- **Phase 1 — Foundation**:
  - Complete modular `ultron/` directory structure.
  - Responsive obsidian-black HUD (`Home`, `AI Chat`, `Voice Assistant`, `AI Models`, `Memory`, `Projects`, `Documents`, `Tasks & Reminders`, `Settings`, `Activity & Security`).
  - Unique irregular, asymmetrical, living red-orange **Organic Plasma Core** (`Canvas 2D`, zero circles/spheres/reactors) with all 7 states (`IDLE`, `LISTENING`, `THINKING`, `SPEAKING`, `HIGH_INTENSITY`, `ERROR`, `SILENT`) and **Low-Performance Mode** for 2 GB RAM laptops.
  - FastAPI backend + SQLite WAL database + owner-aware **Offline Core** (explicitly labeled as offline, not an LLM) + starter test suite.
- **Phase 2 Foundation — Multi-AI Orchestration**:
  - Real backend REST adapters for **Google Gemini**, **OpenAI**, and **Anthropic Claude**.
  - Task-aware model router (coding, reasoning, general, vision-ready), manual override, fallback selection, real **Test Connection** endpoint, token usage ledger, and error handling.
- **Phase 3 Foundation — Three-Layer Memory**:
  - Seeded **Aditya Rajendra Bhakari** profile & 3 projects (`CosmoSpend`, `System Tracker` marked pending source inspection, `Automatic Barrier Gate`).
  - Short-term conversation memory, long-term memory CRUD with conflict scanning + secret-leak guard + fact/assumption flags, and searchable document knowledge base + JSON export.
- **Phase 4 Foundation — Two-Voice & Audio Reactivity**:
  - Selectable **Professional** & **Command** voices persisted in SQLite, speed/volume/mute sliders, instant Stop Speaking / interrupt, **Web Speech API** STT/TTS, and **Web Audio API** `AudioContext` + `AnalyserNode` real FFT mic visualization + acoustic FFT test signal.
- **Productivity & Security Foundations (Phase 5–6 Ready)**:
  - Real SQLite tasks/reminders with basic natural-language quick-add parser (`"remind me to ... tomorrow"`).
  - Document upload & text extraction (`.txt`, `.md`, `.csv`, `.json`, source code; honest notice for binary PDF/DOCX).
  - Owner passphrase authentication (`scrypt` + HMAC cookie), audit log, 3-level permission registry (`READ`/`PROPOSE`/`EXECUTE`), and functional **Emergency Stop Tools** kill switch.

## Upcoming Phases

| Phase | Focus | Key Milestones |
| --- | --- | --- |
| **Phase 2 (Live Verification)** | Cloud LLM Keys | Connect live `GEMINI_API_KEY` (and optional OpenAI/Claude), benchmark latency, tune prompts for EN/HI/MR and teaching mode. |
| **Phase 3 (Expansion)** | Deep Memory | Inspect actual **System Tracker** & **CosmoSpend** source repos, auto-extract approved memory candidates with confirmation cards, add optional embeddings (`pgvector` on cloud). |
| **Phase 4 (Neural Voice)** | Studio TTS | Optional neural TTS streaming into Web Audio `AnalyserNode` for raw PCM waveform lip-sync. |
| **Phase 5 (Research & Parsing)** | Internet & Docs | Live web search tool with source citations & freshness checks, `pypdf`/`python-docx` extraction, deeper coding tutor exercises. |
| **Phase 6 (Guarded Local Agent)** | Computer Control | Companion local agent strictly limited to approved folders & launchable apps, interactive `PROPOSE → CONFIRM → EXECUTE` cards, OS-level reminders. |
| **Phase 7 (Advanced ULTRON)** | Vision & Automation | Explicit opt-in camera/screenshot analysis, smart-device hooks, weekly progress summaries, cloud deployment (Cloud Run / PostgreSQL). |

## Progress Log
- **2026-12-28**: Environment inspected, specification analyzed, architecture/security/API docs created, Phase 1 full-stack build initiated.
- **2026-12-28 (QA & Polish Pass)**: Added pure-stdlib `.docx` extraction (zip-bomb capped), brute-force login rate limiting (5/min), `AbortController` request cancellation, volumetric plasma edges + Static Minimal Mode toggle, full Edit/Delete controls (Memory, Projects, Tasks, Messages), chat Copy/Rename/Pin & manual provider override, drag-and-drop Document search, weekly SQL task stats, model breakdown ledger, PWA manifest/icon, zero-dependency 14-suite test runner (`tests/run_tests.py`), desktop (`1280×720`) & mobile (`390×844`) visual QA fixes (0 console errors), and clean repackaged `ultron-v1.0.zip`.
