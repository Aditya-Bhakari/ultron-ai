"""Initial owner profile and projects for Aditya Rajendra Bhakari."""

from __future__ import annotations

import json
import uuid

from database.db import db, utc_now_iso

INITIAL_MEMORIES: list[dict] = [
    {
        "layer": "profile",
        "category": "Personal Information",
        "memory_key": "owner_identity",
        "title": "Owner Identity & Location",
        "content": (
            "Primary owner: Aditya Rajendra Bhakari. Location: YourCity, Kolhapur district, "
            "Maharashtra, India."
        ),
        "tags": ["identity", "owner", "aditya", "gadhinglaj", "kolhapur", "maharashtra", "india"],
        "confidence": "confirmed",
        "pinned": 1,
    },
    {
        "layer": "profile",
        "category": "Education",
        "memory_key": "current_degree",
        "title": "Current Engineering Degree",
        "content": (
            "Bachelor of Technology (B.Tech) in Computer Science and Engineering. "
            "First year student at an autonomous engineering college. Expected graduation: 2030."
        ),
        "tags": ["education", "btech", "cse", "college", "2030", "first year"],
        "confidence": "confirmed",
        "pinned": 1,
    },
    {
        "layer": "profile",
        "category": "Education",
        "memory_key": "academic_background",
        "title": "Academic History & Entrance Exams",
        "content": (
            "10th: Maharashtra SSC. "
            "12th: Maharashtra HSC. "
            "Entrance exams: MHT-CET / JEE Main (add exact percentiles privately in Memory)."
        ),
        "tags": ["education", "ssc", "hsc", "mht-cet", "jee", "academics"],
        "confidence": "confirmed",
        "pinned": 0,
    },
    {
        "layer": "profile",
        "category": "Languages",
        "memory_key": "spoken_languages",
        "title": "Language Proficiency",
        "content": (
            "Comfortable speaking, reading and writing: English, Marathi, and Hindi. "
            "Can speak: Kannada. Beginner currently learning: German."
        ),
        "tags": ["languages", "english", "marathi", "hindi", "kannada", "german", "multilingual"],
        "confidence": "confirmed",
        "pinned": 0,
    },
    {
        "layer": "profile",
        "category": "Technical Skills",
        "memory_key": "programming_skills",
        "title": "Programming Languages & Learning Level",
        "content": (
            "Python: working knowledge, currently learning and practising. "
            "C programming: currently learning. "
            "HTML, CSS, JavaScript: practical project experience. "
            "Vibe coding: learning and experimenting with AI tools. "
            "Tools: VS Code, Arduino IDE, ChatGPT, Claude, YouTube learning resources."
        ),
        "tags": ["skills", "python", "c", "html", "css", "javascript", "vscode", "arduino", "learning"],
        "confidence": "confirmed",
        "pinned": 1,
    },
    {
        "layer": "profile",
        "category": "Soft Skills",
        "memory_key": "soft_skills",
        "title": "Core Soft Skills",
        "content": "Communication, teamwork, problem-solving, creativity, and adaptability.",
        "tags": ["soft skills", "communication", "teamwork", "problem-solving"],
        "confidence": "confirmed",
        "pinned": 0,
    },
    {
        "layer": "long_term",
        "category": "Career Goals",
        "memory_key": "career_vision",
        "title": "Career Direction & Target Companies",
        "content": (
            "Long-term goal: become a skilled software engineer at a leading technology company. "
            "Interests: Web Development, Artificial Intelligence, and Cybersecurity. "
            "Dream companies: Google, Microsoft, Amazon, and leading IT firms. "
            "Prefers practical experience and learning while building real projects."
        ),
        "tags": ["career", "google", "microsoft", "amazon", "ai", "cybersecurity", "web dev", "internship"],
        "confidence": "confirmed",
        "pinned": 1,
    },
    {
        "layer": "long_term",
        "category": "Hardware Constraints",
        "memory_key": "laptop_specs",
        "title": "Primary Laptop Hardware Limits",
        "content": (
            "Reported laptop: Micromax Canvas Lapbook L1160 (~2 GB RAM, ~30 GB storage). "
            "Do NOT recommend heavy local LLMs, Electron bloat, or RAM-heavy IDEs/databases. "
            "Prioritize lightweight UI, cloud AI inference, minimal background services, and Low-Performance Mode."
        ),
        "tags": ["hardware", "laptop", "micromax", "2gb", "ram", "performance", "low-resource"],
        "confidence": "confirmed",
        "pinned": 1,
    },
    {
        "layer": "long_term",
        "category": "Preferences",
        "memory_key": "teaching_preference",
        "title": "Preferred Teaching Approach",
        "content": (
            "When teaching programming concepts: explain simply, give an example, show practical code, "
            "walk through the code line-by-line, provide a practice exercise, and review Aditya's solution."
        ),
        "tags": ["preferences", "teaching", "learning", "coding", "python", "c"],
        "confidence": "confirmed",
        "pinned": 0,
    },
]

INITIAL_PROJECTS: list[dict] = [
    {
        "slug": "cosmospend",
        "name": "CosmoSpend",
        "category": "Web Development",
        "status": "Active — Frontend Complete",
        "description": (
            "AI-assisted space-themed personal expense tracker running locally in the browser."
        ),
        "tech_stack": ["HTML", "CSS", "Vanilla JavaScript", "Canvas API", "LocalStorage"],
        "features": [
            "Add, edit and delete expenses",
            "Color-coded categories",
            "Monthly budget progress",
            "Expense charts",
            "Home, History and Analytics sections",
            "CSV import and export",
            "Dark / light theme",
            "LocalStorage persistence",
        ],
        "planned_improvements": [
            "Backend database persistence (e.g., SQLite / PostgreSQL)",
            "Custom domain & secure deployment",
            "Multi-device sync with owner authentication",
        ],
        "inspection_note": "Architecture supplied by owner profile; source files not yet uploaded to ULTRON.",
        "progress": 68,
    },
    {
        "slug": "system-tracker",
        "name": "System Tracker",
        "category": "Web Development",
        "status": "Pending Source Inspection",
        "description": (
            "AI-assisted web project registered in owner profile. Actual functionality is intentionally "
            "left unassumed until source files are inspected."
        ),
        "tech_stack": ["Web (awaiting source inspection)"],
        "features": [
            "To be cataloged after uploading source files to Documents",
        ],
        "planned_improvements": [
            "Upload project source code for accurate architecture review",
        ],
        "inspection_note": (
            "Verified rule: ULTRON will NOT invent or assume features of System Tracker until real files are inspected."
        ),
        "progress": 30,
    },
    {
        "slug": "automatic-barrier-gate",
        "name": "Automatic Barrier Gate",
        "category": "Electronics / Arduino",
        "status": "College Prototype",
        "description": (
            "College electronics project that detects an approaching vehicle and automatically raises/lowers a barrier."
        ),
        "tech_stack": ["Arduino UNO", "Ultrasonic Sensor", "Servo Motor", "Arduino IDE (C/C++)"],
        "features": [
            "Vehicle proximity detection via ultrasonic sensor",
            "Automated servo-actuated barrier arm",
        ],
        "planned_improvements": [
            "Add debounce/filtering for stable distance readings",
            "Optional LED status indicators or LCD counter",
            "Upload .ino sketch to Documents for code optimization",
        ],
        "inspection_note": "Hardware components confirmed by owner profile; sketch (.ino) not yet uploaded.",
        "progress": 75,
    },
]

INITIAL_TASKS: list[dict] = [
    {
        "title": "Practise Python functions & loops (30 min)",
        "notes": "Focus on writing clean functions with docstrings and input validation.",
        "category": "Learning",
        "priority": "high",
        "project_slug": None,
    },
    {
        "title": "Upload System Tracker source files to Documents",
        "notes": "Allows ULTRON to inspect real code instead of guessing architecture.",
        "category": "Projects",
        "priority": "normal",
        "project_slug": "system-tracker",
    },
    {
        "title": "Configure GEMINI_API_KEY in backend .env (optional free tier)",
        "notes": "Unlocks live cloud AI reasoning beyond the built-in Offline Core.",
        "category": "ULTRON Setup",
        "priority": "normal",
        "project_slug": None,
    },
    {
        "title": "Plan CosmoSpend backend migration schema",
        "notes": "Move expenses from LocalStorage to SQLite/PostgreSQL with CSV backup intact.",
        "category": "Projects",
        "priority": "low",
        "project_slug": "cosmospend",
    },
]


def seed_initial_data() -> None:
    """Idempotently populate owner profile, projects, defaults, and starter tasks."""
    now = utc_now_iso()

    if not db.get_setting("seeded_v1"):
        with db.connect() as conn:
            # Memories
            existing_keys = {
                row["memory_key"]
                for row in conn.execute("SELECT memory_key FROM memories WHERE memory_key != ''").fetchall()
            }
            for item in INITIAL_MEMORIES:
                if item["memory_key"] in existing_keys:
                    continue
                conn.execute(
                    """
                    INSERT INTO memories
                    (id, layer, category, memory_key, title, content, tags, confidence, source, pinned, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'owner_seed', ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        item["layer"],
                        item["category"],
                        item["memory_key"],
                        item["title"],
                        item["content"],
                        json.dumps(item["tags"]),
                        item["confidence"],
                        item["pinned"],
                        now,
                        now,
                    ),
                )

            # Projects
            slug_to_id: dict[str, str] = {}
            for row in conn.execute("SELECT id, slug FROM projects").fetchall():
                slug_to_id[row["slug"]] = row["id"]

            for proj in INITIAL_PROJECTS:
                if proj["slug"] in slug_to_id:
                    continue
                pid = str(uuid.uuid4())
                slug_to_id[proj["slug"]] = pid
                conn.execute(
                    """
                    INSERT INTO projects
                    (id, slug, name, category, status, description, tech_stack, features,
                     planned_improvements, inspection_note, progress, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pid,
                        proj["slug"],
                        proj["name"],
                        proj["category"],
                        proj["status"],
                        proj["description"],
                        json.dumps(proj["tech_stack"]),
                        json.dumps(proj["features"]),
                        json.dumps(proj["planned_improvements"]),
                        proj["inspection_note"],
                        proj["progress"],
                        now,
                        now,
                    ),
                )

            # Starter tasks (only when table is empty)
            task_count = conn.execute("SELECT COUNT(*) AS c FROM tasks").fetchone()["c"]
            if task_count == 0:
                for task in INITIAL_TASKS:
                    conn.execute(
                        """
                        INSERT INTO tasks
                        (id, title, notes, category, priority, due_date, reminder_at,
                         reminder_channel, completed, project_id, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, NULL, NULL, 'dashboard_only', 0, ?, ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            task["title"],
                            task["notes"],
                            task["category"],
                            task["priority"],
                            slug_to_id.get(task["project_slug"]) if task["project_slug"] else None,
                            now,
                            now,
                        ),
                    )

            # Starter welcome conversation
            conv_count = conn.execute("SELECT COUNT(*) AS c FROM conversations").fetchone()["c"]
            if conv_count == 0:
                cid = str(uuid.uuid4())
                conn.execute(
                    """
                    INSERT INTO conversations (id, title, language, pinned, summary, created_at, updated_at)
                    VALUES (?, ?, 'en', 1, ?, ?, ?)
                    """,
                    (
                        cid,
                        "ULTRON Initialization",
                        "Initial system greeting with seeded owner profile.",
                        now,
                        now,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO messages
                    (id, conversation_id, role, content, provider, model, is_offline_core, created_at)
                    VALUES (?, ?, 'assistant', ?, 'local_core', 'ultron-local-core-v1', 1, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        cid,
                        (
                            "ULTRON online. Good day, Aditya.\n\n"
                            "Your personal profile, academic background, career goals, hardware limits "
                            "(Micromax Canvas Lapbook L1160 — 2 GB RAM), and three projects (**CosmoSpend**, "
                            "**System Tracker**, and **Automatic Barrier Gate**) are loaded in local memory.\n\n"
                            "**Transparent status:** No cloud AI API key is currently connected in `.env`, so "
                            "replies right now run on the built-in **Offline Core** (grounded in your real SQLite "
                            "memory, projects, tasks, and uploaded documents). Add a free-tier `GEMINI_API_KEY` "
                            "(or OpenAI / Claude key) in `.env` and restart to activate live cloud reasoning.\n\n"
                            "Try asking:\n"
                            "- *\"Summarize my current projects\"*\n"
                            "- *\"What should I learn next?\"*\n"
                            "- *\"Help me improve CosmoSpend\"*\n"
                            "- *\"Explain Python loops in teaching mode\"*"
                        ),
                        now,
                    ),
                )

        db.set_setting("seeded_v1", True)
        db.set_setting("voice_profile", "professional")
        db.set_setting("voice_rate", 1.0)
        db.set_setting("voice_volume", 0.92)
        db.set_setting("voice_muted", False)
        db.set_setting("low_perf_mode", True)
        db.set_setting("teaching_mode", True)
        db.set_setting("preferred_language", "en")
        db.set_setting("selected_provider", "auto")
        db.set_setting("selected_model", "")
        db.set_setting("fallback_provider", "local_core")
        db.set_setting("emergency_stop", False)
        db.log_activity(
            event_type="system.init",
            severity="info",
            actor="system",
            message="ULTRON Phase 1 initialized with Aditya Rajendra Bhakari owner profile and 3 projects.",
        )
