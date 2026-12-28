#!/usr/bin/env python3
"""Zero-dependency end-to-end verification suite for PROJECT ULTRON.

Runs cleanly on Python 3.10+ without needing pytest or httpx installed.
Uses an isolated temporary SQLite database and documents folder so your real
database/ultron.db is never modified.
"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402

from ai.orchestrator import classify_task, orchestrator  # noqa: E402
from ai.providers.base import ProviderResult  # noqa: E402
from backend.main import app  # noqa: E402
from config.settings import settings  # noqa: E402
from database.db import db  # noqa: E402
from memory.seed_profile import seed_initial_data  # noqa: E402


def build_sample_docx(text: str) -> bytes:
    buf = io.BytesIO()
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>"
    )
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", xml)
    return buf.getvalue()


def main() -> None:
    orig_db = db.db_path
    orig_docs = settings.documents_dir
    orig_keys = (settings.gemini_api_key, settings.openai_api_key, settings.anthropic_api_key)
    orig_auth = settings.auth_required

    with tempfile.TemporaryDirectory() as tmp:
        tpath = Path(tmp)
        db.set_path(tpath / "test_ultron.db")
        settings.documents_dir = tpath / "docs"
        settings.documents_dir.mkdir(parents=True, exist_ok=True)
        settings.gemini_api_key = ""
        settings.openai_api_key = ""
        settings.anthropic_api_key = ""
        settings.auth_required = False
        db.init_schema()
        seed_initial_data()

        # 1. Task classification
        assert classify_task("Debug this Python loop error") == "coding"
        assert classify_task("Design an architecture plan and compare tradeoffs") == "reasoning"
        assert classify_task("Summarize this PDF document notes") == "document_analysis"
        assert classify_task("Analyze this screenshot diagram") == "vision"
        assert classify_task("Good morning ULTRON") == "general"
        assert orchestrator.choose_route("coding") == ("local_core", "ultron-local-core-v1")
        print("PASS 01: Orchestrator task classification & offline routing")

        # 2. Provider failure transparent fallback
        settings.gemini_api_key = "fake-test-key"
        orig_gen = orchestrator.providers["gemini"].generate
        orchestrator.providers["gemini"].generate = lambda *a, **k: ProviderResult(
            ok=False, provider="gemini", model="gemini-2.5-flash", error="HTTP 401"
        )
        res, ttype, note = orchestrator.generate_reply(
            [{"role": "user", "content": "Summarize my projects"}], [], []
        )
        assert res.ok and res.is_offline_core and "Fallback notice" in res.text
        assert "gemini" in note.lower() and ttype == "document_analysis"
        orchestrator.providers["gemini"].generate = orig_gen
        settings.gemini_api_key = ""
        print("PASS 02: Provider failure transparent fallback")

        port = 8017
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
        th = threading.Thread(target=server.run, daemon=True)
        th.start()
        base = f"http://127.0.0.1:{port}"
        for _ in range(40):
            try:
                with urllib.request.urlopen(f"{base}/api/health", timeout=2) as r:
                    if r.status == 200:
                        break
            except Exception:
                time.sleep(0.1)

        def req(method: str, path: str, body: dict | None = None, cookie: str | None = None):
            data = json.dumps(body).encode("utf-8") if body is not None else None
            headers = {"Content-Type": "application/json"} if data else {}
            if cookie:
                headers["Cookie"] = cookie
            r = urllib.request.Request(base + path, data=data, headers=headers, method=method)
            try:
                with urllib.request.urlopen(r, timeout=5) as resp:
                    raw = resp.read().decode("utf-8")
                    return resp.status, json.loads(raw) if raw else {}, resp.headers
            except urllib.error.HTTPError as exc:
                raw = exc.read().decode("utf-8", errors="ignore")
                try:
                    parsed = json.loads(raw)
                except Exception:
                    parsed = {"raw": raw}
                return exc.code, parsed, exc.headers

        def upload(fname: str, content: bytes, ctype: str = "text/plain"):
            boundary = "----UltronTestBoundary"
            payload = (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="file"; filename="{fname}"\r\n'
                f"Content-Type: {ctype}\r\n\r\n"
            ).encode("utf-8") + content + f"\r\n--{boundary}--\r\n".encode("utf-8")
            r = urllib.request.Request(
                base + "/api/documents/upload",
                data=payload,
                headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(r, timeout=5) as resp:
                    return resp.status, json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                return exc.code, json.loads(exc.read().decode("utf-8"))

        try:
            # 3. Health + strict offline CSP + security headers
            st, j, h = req("GET", "/api/health")
            assert st == 200 and j["assistant"] == "ULTRON"
            assert h.get("x-content-type-options") == "nosniff"
            assert h.get("x-frame-options") == "DENY"
            csp = h.get("content-security-policy", "")
            assert "default-src 'self'" in csp and "googleapis" not in csp
            print("PASS 03: Health + strict offline CSP & security headers")

            # 4. System status, current task, security posture & weather honesty
            st, sys_s, _ = req("GET", "/api/system/status")
            assert st == 200 and sys_s["current_task"] is not None
            assert sys_s["security"]["shell_access"] is False
            assert sys_s["weather_configured"] is False
            st, wx, _ = req("GET", "/api/system/weather")
            assert st == 200 and wx["configured"] is False
            print("PASS 04: System status, current task, security posture & weather honesty")

            # 5. Seeded owner profile & 3 projects + edit/delete project
            st, projs, _ = req("GET", "/api/projects")
            slugs = {p["slug"]: p for p in projs["projects"]}
            assert {"cosmospend", "system-tracker", "automatic-barrier-gate"} <= set(slugs.keys())
            assert "NOT invent" in slugs["system-tracker"]["inspection_note"]
            st, np, _ = req("POST", "/api/projects", {"name": "Temp Lab", "description": "Testing CRUD", "progress": 15, "tech_stack": ["Python"]})
            assert st == 200
            npid = np["project"]["id"]
            st, ep, _ = req("PATCH", f"/api/projects/{npid}", {"progress": 55, "status": "In Progress"})
            assert st == 200 and ep["project"]["progress"] == 55
            st, _, _ = req("DELETE", f"/api/projects/{npid}")
            assert st == 200
            print("PASS 05: Seeded projects + project create/edit/delete CRUD")

            # 6. Chat persistence, multilingual, honesty, rename/pin & message delete
            st, chat, _ = req("POST", "/api/chat", {"message": "Summarize my current projects"})
            cid = chat["conversation"]["id"]
            um_id = chat["user_message"]["id"]
            assert st == 200 and chat["assistant_message"]["is_offline_core"] is True
            st, edu, _ = req("POST", "/api/chat", {"conversation_id": cid, "message": "Tell me my education background"})
            assert st == 200 and "XX.XX%" in edu["assistant_message"]["content"]
            st, cyb, _ = req("POST", "/api/chat", {"conversation_id": cid, "message": "How does cybersecurity work in ULTRON?"})
            assert st == 200 and "scrypt" in cyb["assistant_message"]["content"].lower()
            st, mr, _ = req("POST", "/api/chat", {"conversation_id": cid, "message": "नमस्कार ULTRON कसा आहेस"})
            assert st == 200 and "आदित्य" in mr["assistant_message"]["content"]
            st, web, _ = req("POST", "/api/chat", {"conversation_id": cid, "message": "Search the internet for AI news"})
            assert st == 200 and "not" in web["assistant_message"]["content"].lower()
            st, ren, _ = req("PATCH", f"/api/conversations/{cid}", {"title": "Renamed Chat", "pinned": True})
            assert st == 200 and ren["conversation"]["title"] == "Renamed Chat" and ren["conversation"]["pinned"] is True
            st, _, _ = req("DELETE", f"/api/conversations/{cid}/messages/{um_id}")
            assert st == 200
            print("PASS 06: Chat CRUD, rename/pin, delete message, Marathi & honesty checks")

            # 7. Models overview breakdown & unconfigured test honesty
            st, mod, _ = req("GET", "/api/models")
            assert st == 200 and len(mod["provider_breakdown"]) >= 1
            for pid in ["gemini", "openai", "anthropic"]:
                st, tr, _ = req("POST", "/api/models/test", {"provider": pid})
                assert st == 200 and tr["ok"] is False and "not set" in tr["message"].lower()
            st, _, _ = req("PUT", "/api/models/selection", {"selected_provider": "gemini", "selected_model": "gemini-2.5-pro", "fallback_provider": "local_core"})
            assert st == 200
            print("PASS 07: Model selection, breakdown & honest unconfigured reporting")

            # 8. Memory CRUD, edit, secret guard, SQL counts & conflict scan
            st, bad, _ = req("POST", "/api/memory", {"layer": "long_term", "title": "Key", "content": "OPENAI_API_KEY=sk-1234567890abcdefghijklmnop"})
            assert st == 400
            st, m1, _ = req("POST", "/api/memory", {"layer": "long_term", "category": "Lang", "memory_key": "german_level", "title": "German A", "content": "Studying A1."})
            st, m2, _ = req("POST", "/api/memory", {"layer": "long_term", "category": "Lang", "memory_key": "german_level", "title": "German B", "content": "Finished greetings."})
            st, ml, _ = req("GET", "/api/memory")
            assert any(c["key"] == "german_level" for c in ml["conflicts"])
            assert ml["counts"]["profile"] == 6
            st, m2u, _ = req("PATCH", f"/api/memory/{m2['memory']['id']}", {"content": "Studying A1."})
            assert st == 200 and m2u["memory"]["content"] == "Studying A1."
            st, ml2, _ = req("GET", "/api/memory")
            assert not any(c["key"] == "german_level" for c in ml2["conflicts"])
            print("PASS 08: Memory CRUD, edit, conflict resolution & secret guard")

            # 9. Document upload: code, stdlib DOCX, PDF honesty, search & traversal defense
            st, bad_up = upload("hack.exe", b"MZ", "application/octet-stream")
            assert st == 400
            st, ino_up = upload("../evil/barrier_gate.ino", b"const int trigPin = 9;\nvoid setup() {}\n")
            assert st == 200 and ino_up["document"]["original_name"] == "barrier_gate.ino"
            st, docx_up = upload("study_notes.docx", build_sample_docx("Arduino ultrasonic sensor notes"), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            assert st == 200 and docx_up["document"]["parse_status"] == "indexed"
            assert "ultrasonic" in docx_up["document"]["preview"].lower()
            st, srch, _ = req("GET", "/api/documents?q=ultrasonic")
            assert st == 200 and len(srch["documents"]) == 1
            st, pdf_up = upload("notes.pdf", b"%PDF-1.4", "application/pdf")
            assert st == 200 and pdf_up["document"]["parse_status"] == "parser_required"
            print("PASS 09: Document upload (code + stdlib DOCX + search + PDF honesty + traversal guard)")

            # 10. Tasks quick-add, manual add, edit, toggle & real SQL stats
            st, tk, _ = req("POST", "/api/tasks/quick-add", {"command": "ULTRON, remind me to practise Python tomorrow"})
            assert st == 200 and tk["task"]["due_date"] and tk["task"]["reminder_channel"] == "dashboard_only"
            st, tk_e, _ = req("PATCH", f"/api/tasks/{tk['task']['id']}", {"priority": "high", "completed": True})
            assert st == 200 and tk_e["task"]["priority"] == "high" and tk_e["task"]["completed"] is True
            st, tl, _ = req("GET", "/api/tasks")
            assert tl["stats"]["completed"] >= 1 and "open" in tl["stats"]
            print("PASS 10: Tasks quick-add, edit, complete & SQL summary stats")

            # 11. Settings (static plasma + auto-speak) & Emergency Stop + severity filter
            st, cfg, _ = req("PATCH", "/api/settings", {"voice_profile": "command", "plasma_static_mode": True, "auto_speak": True})
            assert st == 200 and cfg["settings"]["plasma_static_mode"] is True and cfg["settings"]["auto_speak"] is True
            st, _, _ = req("POST", "/api/tools/emergency-stop", {"active": True})
            st, tools, _ = req("GET", "/api/tools")
            assert tools["emergency_stop"] is True and all(not t["runtime_enabled"] for t in tools["tools"])
            st, sec_logs, _ = req("GET", "/api/activity?severity=security")
            assert st == 200 and any(e["event_type"] == "security.emergency_stop" for e in sec_logs["events"])
            print("PASS 11: Settings, static plasma, auto-speak, emergency stop & severity filter")

            # 12. Static assets (index, manifest, icon, JS)
            for asset in ["/", "/manifest.json", "/icon.svg", "/css/tokens.css", "/js/plasma.js"]:
                with urllib.request.urlopen(base + asset, timeout=5) as resp:
                    assert resp.status == 200
            print("PASS 12: Static assets & PWA manifest/icon serving")

            # 13. Privacy: clear all conversations
            st, clr, _ = req("DELETE", "/api/conversations")
            assert st == 200 and clr["deleted"] >= 1
            st, convs_after, _ = req("GET", "/api/conversations")
            assert len(convs_after["conversations"]) == 0
            print("PASS 13: Clear conversation history privacy control")

            # 14. Passphrase scrypt lock, brute-force 429 rate limit, unlock & session revoke
            st, _, hdrs = req("POST", "/api/auth/setup", {"passphrase": "UltraStrongPassword#2030"})
            assert st == 200
            st, _, _ = req("GET", "/api/memory")
            assert st == 401
            statuses = [req("POST", "/api/auth/login", {"passphrase": "wrong"})[0] for _ in range(6)]
            assert 401 in statuses and 429 in statuses, f"Expected 401 & 429, got {statuses}"
            # Reset login limiter state just for verifying valid unlock after lockout test
            from backend.routes.auth import _login_limiter
            _login_limiter._buckets.clear()
            st, _, hdrs2 = req("POST", "/api/auth/login", {"passphrase": "UltraStrongPassword#2030"})
            assert st == 200
            cookie2 = hdrs2.get("Set-Cookie", "").split(";")[0]
            st, _, _ = req("GET", "/api/memory", cookie=cookie2)
            assert st == 200
            st, _, _ = req("POST", "/api/auth/revoke-all", cookie=cookie2)
            assert st == 200
            st, _, _ = req("GET", "/api/memory", cookie=cookie2)
            assert st == 401
            print("PASS 14: scrypt passphrase lock, brute-force 429 guard & session revocation")

            print("\nALL 14 END-TO-END VERIFICATION SUITES PASSED!")
        finally:
            server.should_exit = True
            th.join(timeout=3)

    db.set_path(orig_db)
    settings.documents_dir = orig_docs
    settings.gemini_api_key, settings.openai_api_key, settings.anthropic_api_key = orig_keys
    settings.auth_required = orig_auth


if __name__ == "__main__":
    main()
