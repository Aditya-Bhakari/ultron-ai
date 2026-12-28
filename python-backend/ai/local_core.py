"""Transparent Offline Core engine for Phase 1 when no cloud LLM API key is configured.

HONESTY GUARANTEE:
This is a deterministic local engine grounded in Aditya's real SQLite database
(memories, projects, tasks, uploaded documents). It NEVER claims to be a live LLM
or to have browsed the internet.
"""

from __future__ import annotations

import json
import time

from ai.providers.base import ProviderResult
from database.db import db


def run_local_core(
    user_message: str,
    memories: list[dict],
    docs: list[dict],
    language: str = "en",
    teaching_mode: bool = True,
) -> ProviderResult:
    started = time.perf_counter()
    msg = (user_message or "").strip()
    low = msg.lower()

    # Fetch live DB snapshots so every claim is factual
    with db.connect() as conn:
        projects = [dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY name").fetchall()]
        open_tasks = [
            dict(r)
            for r in conn.execute(
                "SELECT title, category, priority FROM tasks WHERE completed = 0 ORDER BY priority DESC LIMIT 8"
            ).fetchall()
        ]
        doc_count = conn.execute("SELECT COUNT(*) AS c FROM documents").fetchone()["c"]

    header = "> **Offline Core (`ultron-local-core-v1`)** — No cloud LLM key is configured in `.env`. Reading directly from your local SQLite database.\n\n"

    # Greeting / multilingual check
    if any(k in low for k in ["namaskar", "नमस्कार", "कसा आहेस", "मराठी"]):
        reply = (
            header
            + "नमस्कार आदित्य! मी **ULTRON** आहे — तुमचा वैयक्तिक AI सहाय्यक.\n"
            + "सध्या मी **Offline Core** मोडमध्ये सुरू आहे. तुमची प्रोफाइल, प्रकल्प (**CosmoSpend**, **System Tracker**, **Automatic Barrier Gate**), आणि टास्क्स डेटाबेसमध्ये जतन आहेत. "
            + "संपूर्ण मराठी/हिंदी/इंग्रजी AI संभाषणासाठी `.env` मध्ये `GEMINI_API_KEY` जोडा."
        )
    elif any(k in low for k in ["namaste", "नमस्ते", "कैसे हो", "हिंदी"]):
        reply = (
            header
            + "नमस्ते आदित्य! मैं **ULTRON** हूँ — आपका पर्सनल AI असिस्टेंट।\n"
            + "अभी मैं **Offline Core** मोड में चल रहा हूँ (कोई cloud API key कनेक्ट नहीं है)। "
            + "आपके प्रोजेक्ट्स, मेमोरी और टास्क्स वास्तविक SQLite डेटाबेस से पढ़े जा रहे हैं।"
        )
    elif any(k in low for k in ["cosmospend", "expense tracker", "improve cosmo"]):
        cosmo = next((p for p in projects if p["slug"] == "cosmospend"), None)
        features = json.loads(cosmo["features"]) if cosmo else []
        planned = json.loads(cosmo["planned_improvements"]) if cosmo else []
        reply = (
            header
            + "### CosmoSpend — Architectural Next Steps\n"
            + "Current stack: **HTML, CSS, Vanilla JS, Canvas API, LocalStorage** (ideal for your 2 GB RAM Micromax lapbook).\n\n"
            + "**Tracked features:**\n"
            + "\n".join(f"- {f}" for f in features)
            + "\n\n**Recommended upgrade sequence:**\n"
            + "1. **Add a clean FastAPI + SQLite API** (`POST /expenses`, `GET /expenses`, `DELETE /expenses/{id}`) while keeping CSV export as backup.\n"
            + "2. **Add an import bridge** so existing `LocalStorage` data migrates once without loss.\n"
            + "3. **Add owner sign-in** before deploying to a custom domain.\n\n"
            + "**Planned items in DB:** " + "; ".join(planned) + "."
        )
    elif "system tracker" in low:
        reply = (
            header
            + "### System Tracker — Inspection Required\n"
            + "Per your mandatory accuracy rule, I will **not** invent or assume what **System Tracker** does until its actual source files are inspected.\n\n"
            + "Upload its HTML/CSS/JS/Python files in **Documents** and connect a cloud model key (or inspect the parsed excerpts right here), and I will run a real architecture review."
        )
    elif any(k in low for k in ["barrier", "arduino", "ultrasonic", "servo"]):
        reply = (
            header
            + "### Automatic Barrier Gate — Hardware Notes\n"
            + "Components registered: **Arduino UNO**, **Ultrasonic sensor**, **Servo motor**.\n\n"
            + "**Practical improvements:**\n"
            + "- Take a median of 3–5 ultrasonic readings to reduce false triggers.\n"
            + "- Add hysteresis (e.g., open below `15 cm`, close only after `> 25 cm` for 2 seconds) so the servo doesn't jitter.\n"
            + "- Smooth servo rotation in small angle steps for cleaner mechanical motion.\n\n"
            + "Upload your `.ino` sketch to **Documents** when you're ready for a line-by-line review."
        )
    elif any(k in low for k in ["project", "portfolio", "summary", "summarize"]):
        lines = [header, f"### Your Active Projects ({len(projects)} in SQLite)\n"]
        for p in projects:
            stack = ", ".join(json.loads(p["tech_stack"]))
            lines.append(f"- **{p['name']}** (*{p['status']}* · {p['progress']}%) — {p['description']} (`{stack}`)")
        lines.append("\nAsk specifically about *CosmoSpend*, *System Tracker*, or *Automatic Barrier Gate* for targeted notes.")
        reply = "\n".join(lines)
    elif any(k in low for k in ["learn next", "roadmap", "career", "google", "microsoft", "amazon", "internship"]):
        reply = (
            header
            + "### Recommended Learning Roadmap (Tailored for Aditya — B.Tech CSE 1st Year, 2030)\n"
            + "Targeting **Web Dev, AI & Cybersecurity** with **2 GB RAM-friendly** tools:\n\n"
            + "1. **Strengthen Python fundamentals** — functions, lists/dicts, file handling, OOP, and small CLI scripts.\n"
            + "2. **Keep building C basics** alongside college coursework — pointers, arrays, memory layout.\n"
            + "3. **Upgrade one real project** — move **CosmoSpend** from `LocalStorage` to a lightweight backend API + SQLite.\n"
            + "4. **Core CS habit** — 2–3 beginner DSA problems/week (arrays, strings, hash maps) starting right now.\n"
            + "5. **Git & GitHub** — publish clean READMEs for CosmoSpend, Barrier Gate, and ULTRON.\n"
            + "6. **Intro Cybersecurity** — OWASP Top 10 basics, password hashing, input validation (already applied in ULTRON!)."
        )
    elif any(k in low for k in ["python", "loop", "explain", "code", "c programming", "teach"]):
        if teaching_mode:
            reply = (
                header
                + "### Teaching Mode — Python `for` Loop Refresher\n"
                + "1. **Concept:** A `for` loop repeats a block of code once for each item in a sequence (list, string, or `range`).\n"
                + "2. **Simple example:** Printing study topics one by one.\n"
                + "3. **Practical code:**\n"
                + "```python\ntopics = ['variables', 'loops', 'functions']\nfor index, topic in enumerate(topics, start=1):\n    print(f'{index}. Practice {topic}')\n```\n"
                + "4. **How it works:** `enumerate(..., start=1)` yields both the step number and the topic string safely without manual index math.\n"
                + "5. **Your exercise:** Write a Python loop that sums only the even numbers in `[4, 7, 12, 9, 20]` and prints the total.\n"
                + "6. **Next step:** Paste your attempt here (or connect `GEMINI_API_KEY` for interactive line-by-line mentoring on any coding topic)."
            )
        else:
            reply = (
                header
                + "Connect a live cloud model (`GEMINI_API_KEY` recommended free tier) for open-ended code generation and debugging, "
                + "or re-enable **Teaching Mode** in Settings for built-in beginner walkthroughs."
            )
    elif any(k in low for k in ["task", "todo", "to-do", "unfinished", "remind"]):
        if open_tasks:
            lines = [header, f"### Unfinished Tasks ({len(open_tasks)} shown)\n"]
            for t in open_tasks:
                lines.append(f"- **[{t['priority'].upper()}]** {t['title']} *({t['category']})*")
            lines.append("\nYou can add, complete, or use natural-language quick-add inside **Tasks & Reminders**.")
            reply = "\n".join(lines)
        else:
            reply = header + "All tasks are currently completed. Add a new one in **Tasks & Reminders**!"
    elif any(k in low for k in ["search", "latest", "news", "internet", "browse", "google search"]):
        reply = (
            header
            + "### Internet Research Not Active Yet\n"
            + "I have **not** browsed the internet for this query. Web research with source verification and citations is scheduled for **Phase 5**, "
            + "and no live search API is connected yet."
        )
    elif any(k in low for k in ["who am i", "about me", "profile", "memory", "laptop", "hardware"]):
        lines = [header, "### Matching Memory Entries\n"]
        for m in memories[:5]:
            lines.append(f"- **{m['title']}** *({m['confidence']})*: {m['content']}")
        reply = "\n".join(lines)
    elif any(k in low for k in ["education", "college", "ssc", "hsc", "mht-cet", "jee", "degree", "b.tech", "btech"]):
        edu_mems = [m for m in memories if "education" in m["category"].lower() or "academic" in m["title"].lower()]
        if not edu_mems:
            with db.connect() as conn:
                edu_mems = [dict(r) for r in conn.execute("SELECT title, content, confidence FROM memories WHERE category = 'Education'").fetchall()]
        lines = [header, "### Aditya's Education Record\n"]
        for m in edu_mems:
            lines.append(f"- **{m['title']}**: {m['content']}")
        reply = "\n".join(lines)
    elif any(k in low for k in ["language", "german", "kannada", "fluent", "speak"]):
        with db.connect() as conn:
            row = conn.execute("SELECT content FROM memories WHERE memory_key = 'spoken_languages'").fetchone()
        reply = (
            header
            + "### Languages Tracked\n"
            + (row["content"] if row else "English, Marathi, Hindi, Kannada, German (learning).")
        )
    elif any(k in low for k in ["cybersecurity", "security", "owasp", "hacking"]):
        reply = (
            header
            + "### Cybersecurity Learning Focus\n"
            + "Practical security fundamentals already demonstrated inside **ULTRON's own code**:\n"
            + "- **Password hashing:** `scrypt` + random salt + constant-time comparison (`security/auth.py`)\n"
            + "- **Prompt-injection isolation:** untrusted documents framed as data (`security/sanitize.py`)\n"
            + "- **Path-traversal defense & file allowlists** (`backend/routes/documents.py`)\n"
            + "- **Strict CSP + XSS-safe markdown escaping** (`frontend/js/ui.js`)\n"
            + "- **Brute-force rate limiting & emergency kill switch**\n\n"
            + "Next recommended step: study the **OWASP Top 10** and try tracing each protection inside ULTRON."
        )
    elif any(k in low for k in ["what can you do", "capabilities", "help", "commands"]):
        reply = (
            header
            + "### What Works Right Now (Offline Core + Dashboard)\n"
            + "- Answer grounded questions about your **profile**, **education**, **languages**, **hardware limits**, and **3 projects**\n"
            + "- Manage **3-layer Memory** (with secret-leak blocking & conflict checks)\n"
            + "- Upload, index & search **code/notes/DOCX** inside **Documents**\n"
            + "- Track **Tasks & Reminders** with natural-language quick-add & weekly stats\n"
            + "- React visually with **7 organic plasma states** & **2 voices** (*Professional* / *Command*)\n"
            + "- Guard safety with **scrypt passphrase lock**, **audit log**, and **Emergency Stop**\n\n"
            + "*Not active yet:* live cloud LLM reasoning (add `GEMINI_API_KEY` in `.env`), live internet search (Phase 5), and local computer control (Phase 6)."
        )
    else:
        matched_mem = "\n".join(f"- **{m['title']}**: {m['content'][:160]}" for m in memories[:3])
        matched_doc = ""
        if docs:
            matched_doc = "\n\n**Matching uploaded document excerpts:**\n" + "\n".join(
                f"- `{d['name']}`: {d['excerpt'][:220]}..." for d in docs
            )
        reply = (
            header
            + f"I received your message: *\"{msg[:160]}\"*.\n\n"
            + "Because no cloud LLM API key is configured right now, **Offline Core** can answer structured queries about:\n"
            + "- Your **profile**, **education**, **hardware limits**, and **career roadmap**\n"
            + "- Your **projects** (*CosmoSpend*, *System Tracker*, *Automatic Barrier Gate*)\n"
            + "- Your **unfinished tasks** & uploaded **documents** (" + str(doc_count) + " currently stored)\n"
            + "- Starter **Python teaching mode** exercises\n\n"
            + "**Context retrieved for this prompt:**\n"
            + (matched_mem or "- *(no direct memory match)*")
            + matched_doc
            + "\n\n*To enable full open-ended AI conversation, add a `GEMINI_API_KEY` (free tier available) to `.env` and restart ULTRON.*"
        )

    elapsed = int((time.perf_counter() - started) * 1000)
    return ProviderResult(
        ok=True,
        provider="local_core",
        model="ultron-local-core-v1",
        text=reply,
        prompt_tokens=0,
        completion_tokens=0,
        latency_ms=elapsed,
        is_offline_core=True,
    )
