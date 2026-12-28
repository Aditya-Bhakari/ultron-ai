# PROJECT ULTRON

> *"More than an assistant. An intelligent system built around its owner."*

**ULTRON** is a lightweight, futuristic personal AI assistant featuring a unique, non-circular **organic molten red-orange plasma core**, real-time **Web Audio API** (`AudioContext` + `AnalyserNode`) voice reactivity, two selectable voice personalities (**Professional** & **Command**), multilingual support (English, Hindi, Marathi), three-layer personal memory, project/task/document tracking, and privacy-first security controls.

Designed to run smoothly on low-resource hardware (**2 GB RAM laptops**).

## Three Ready-to-Use Editions in This Repo

| Edition | Path | Best For |
| --- | --- | --- |
| **1. Single-File Offline HTML** | [`standalone/ultron.html`](standalone/ultron.html) | Zero install — double-click to run offline in Chrome/Edge (`localStorage` + optional RAM-only Gemini key). |
| **2. Cloud-Synced Web App** | [`public/`](public/) + [`server.js`](server.js) + [`firestore.rules`](firestore.rules) | Multi-device sync via **Firebase Auth (Google Sign-In)** + **Cloud Firestore** (deployable to Google Cloud Run). |
| **3. Python FastAPI + SQLite Backend** | [`python-backend/`](python-backend/) | Full local backend with server-side `.env` API keys (Gemini, OpenAI, Claude), `.docx` stdlib extraction, `scrypt` passphrase auth, and 14-suite verification runner. |

## Quick Start

### Option A — Instant Single File (No Install)
Open `standalone/ultron.html` in any modern browser.

### Option B — Cloud-Synced Web App (Node.js + Firebase)
1. Copy `firebase-applet-config.example.json` → `firebase-applet-config.json` and `.firebaserc.example` → `.firebaserc` with your Firebase project values.
2. Replace `your-google-account@example.com` in `firestore.rules` and `public/app.js` with your verified Google account email.
3. Deploy `firestore.rules` to your named Firestore database.
4. Run `npm start` and open `http://localhost:8080`.

### Option C — Python FastAPI + SQLite Backend
```bash
cd python-backend
python3 -m venv .venv
source .venv/bin/activate   # Windows: run start.bat
pip install -r requirements.txt
cp .env.example .env        # optionally add GEMINI_API_KEY
python3 run.py              # opens http://localhost:8000
```
Run the zero-dependency test suite anytime:
```bash
python3 tests/run_tests.py
```

## Security & Privacy Notes
- No API keys, `.env` files, databases, or personal exam scores are committed to this public repository.
- In browser modes, optional Gemini API keys stay **strictly in RAM** for the current tab only and are never saved to `localStorage` or Firestore.
- `firestore.rules` enforces strict single-owner verified Google sign-in, schema allowlists, list-element size bounds, server-timestamp integrity, and append-only audit logs.
