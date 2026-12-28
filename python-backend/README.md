# PROJECT ULTRON

> *"More than an assistant. An intelligent system built around its owner."*

**ULTRON** is Aditya Rajendra Bhakari's personal AI assistant — designed with a unique, non-circular **organic red-orange molten plasma core**, real-time Web Audio API reactivity, two selectable voice personalities (**Professional** & **Command**), modular multi-AI orchestration (**Gemini**, **OpenAI**, **Claude**, plus an honest built-in **Offline Core**), three-layer SQLite memory, document indexing, task tracking, and security-first tool guards.

Engineered specifically to run comfortably on low-resource hardware (**Micromax Canvas Lapbook L1160 — 2 GB RAM, ~30 GB storage**).

---

## Quick Start (Beginner-Friendly)

### 1. Requirements
- Python **3.10+** (verified on Python 3.12.16)
- Any modern web browser (Chrome/Edge recommended for Hindi/Marathi speech recognition)
- No Node.js, no Docker, no heavy database server, no local LLM download required!

### 2. Install Lightweight Dependencies
```bash
cd ultron
python3 -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

### 3. Configure Environment Variables (Optional for Phase 1)
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
By default, ULTRON starts cleanly on its **Offline Core** grounded in your real SQLite memory, projects, tasks, and documents — with zero paid API keys required.

To connect a live cloud AI brain (recommended: **Google Gemini free tier**):
```ini
GEMINI_API_KEY=your_key_here
```
See [docs/API_AND_COSTS.md](docs/API_AND_COSTS.md) before enabling any paid API (OpenAI / Anthropic). **Never commit `.env` or share API keys in chat or browser storage.**

### 4. Launch ULTRON
```bash
python3 run.py
```
Open **`http://localhost:8000`** in your browser.
FastAPI interactive OpenAPI docs are also available automatically at **`http://localhost:8000/docs`**.

---

## Key Features in v1.0 (Phase 1 + Foundational Phase 2–4)

- **Organic Molten Plasma Core** (`frontend/js/plasma.js`): Irregular, asymmetrical, living red-orange Canvas 2D entity with 7 states (`IDLE`, `LISTENING`, `THINKING`, `SPEAKING`, `HIGH_INTENSITY`, `ERROR`, `SILENT`) and **Low-Performance Mode** (enabled by default for 2 GB RAM laptops).
- **Real Audio & Two-Voice System** (`frontend/js/audio.js`): Web Audio API `AudioContext` + `AnalyserNode` FFT for microphone input and Acoustic FFT Test, plus **Professional** and **Command** browser voices with speed/volume/mute/interrupt controls.
- **Honest Multi-AI Orchestrator** (`ai/orchestrator.py`): Real REST adapters for Gemini, OpenAI, and Anthropic (stdlib `urllib`, zero bloat), task-based routing, fallback handling, **Test Connection** tool, and token usage ledger.
- **Three-Layer Memory** (`memory/`): Pre-seeded with Aditya's complete profile, academic history, languages, skills, hardware limits, career goals, and 3 projects (**CosmoSpend**, **System Tracker** marked pending source inspection, **Automatic Barrier Gate**). Includes secret-leak blocking, conflict scanning, and JSON export.
- **Documents, Projects & Tasks**: Upload `.txt`/`.md`/`.csv`/`.json`/source code (`.py`, `.c`, `.ino`, `.js`, `.html`, `.css`) for retrieval; natural-language task quick-add (transparently labeled dashboard-only).
- **Security & Privacy** (`security/`, `tools/`): `scrypt` passphrase lock, revocable HMAC-SHA256 `HttpOnly` sessions, rate limiter, CSP & security headers, prompt-injection framing, 3-level permission registry (`READ`/`PROPOSE`/`EXECUTE`), zero unrestricted shell access, and a live **Emergency Stop Tools** button.

---

## Running Tests
Zero-dependency end-to-end verification (14 suites, isolated temp SQLite DB):
```bash
python3 tests/run_tests.py
```
*(Optional `pytest` specs are also included in `tests/test_ultron_api.py` and `tests/test_providers.py`.)*

## Documentation
- [Architecture & Hardware Strategy](docs/ARCHITECTURE.md)
- [APIs, Setup & Cost Guide](docs/API_AND_COSTS.md)
- [Security & Privacy Strategy](docs/SECURITY.md)
- [Phased Roadmap & Progress Log](docs/ROADMAP.md)
- [Testing Guide & QA Checklist](docs/TESTING.md)
