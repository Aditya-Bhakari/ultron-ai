"""Comprehensive API, security, memory, document, task, and auth tests."""

from __future__ import annotations

import io


def test_health_and_security_headers(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["assistant"] == "ULTRON"
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert "content-security-policy" in res.headers


def test_seeded_owner_profile_and_projects(client):
    mem_res = client.get("/api/memory")
    assert mem_res.status_code == 200
    titles = [m["title"] for m in mem_res.json()["memories"]]
    assert "Owner Identity & Location" in titles
    assert "Primary Laptop Hardware Limits" in titles

    proj_res = client.get("/api/projects")
    assert proj_res.status_code == 200
    slugs = {p["slug"]: p for p in proj_res.json()["projects"]}
    assert {"cosmospend", "system-tracker", "automatic-barrier-gate"} <= set(slugs.keys())
    assert "NOT invent" in slugs["system-tracker"]["inspection_note"]


def test_chat_persistence_and_honest_offline_core(client):
    res = client.post("/api/chat", json={"message": "Summarize my current projects"})
    assert res.status_code == 200
    payload = res.json()
    assert payload["assistant_message"]["is_offline_core"] is True
    assert payload["assistant_message"]["provider"] == "local_core"
    assert "CosmoSpend" in payload["assistant_message"]["content"]
    assert "System Tracker" in payload["assistant_message"]["content"]

    cid = payload["conversation"]["id"]
    hist = client.get(f"/api/conversations/{cid}/messages")
    assert hist.status_code == 200
    assert len(hist.json()["messages"]) == 2

    # Honest rule: System Tracker must NOT fabricate uninspected functionality
    st = client.post("/api/chat", json={"conversation_id": cid, "message": "Tell me System Tracker features"})
    assert st.status_code == 200
    assert "not" in st.json()["assistant_message"]["content"].lower()
    assert "inspected" in st.json()["assistant_message"]["content"].lower()

    # Multilingual Marathi support in offline core
    mr = client.post("/api/chat", json={"conversation_id": cid, "message": "नमस्कार ULTRON कसा आहेस"})
    assert mr.status_code == 200
    assert "आदित्य" in mr.json()["assistant_message"]["content"]

    # Honest rule: must not claim web search happened
    web = client.post("/api/chat", json={"conversation_id": cid, "message": "Search the internet for latest AI news"})
    assert web.status_code == 200
    assert "not" in web.json()["assistant_message"]["content"].lower()


def test_memory_crud_secret_guard_and_conflict_detection(client):
    # Secret-like string must be blocked
    bad = client.post(
        "/api/memory",
        json={
            "layer": "long_term",
            "title": "My API key",
            "content": "OPENAI_API_KEY=sk-1234567890abcdefghijklmnop",
        },
    )
    assert bad.status_code == 400

    # Valid memory entries with same memory_key trigger conflict warning
    m1 = client.post(
        "/api/memory",
        json={
            "layer": "long_term",
            "category": "Learning",
            "memory_key": "german_level",
            "title": "German Progress A",
            "content": "Studying A1 basics.",
            "tags": ["german"],
        },
    )
    assert m1.status_code == 200
    m2 = client.post(
        "/api/memory",
        json={
            "layer": "long_term",
            "category": "Learning",
            "memory_key": "german_level",
            "title": "German Progress B",
            "content": "Completed A1 alphabet and greetings.",
            "tags": ["german"],
        },
    )
    assert m2.status_code == 200

    listing = client.get("/api/memory").json()
    assert any(c["key"] == "german_level" for c in listing["conflicts"])

    del_res = client.delete(f"/api/memory/{m2.json()['memory']['id']}")
    assert del_res.status_code == 200


def test_document_upload_indexing_and_safety(client):
    # Disallowed executable extension rejected
    bad = client.post(
        "/api/documents/upload",
        files={"file": ("malware.exe", io.BytesIO(b"MZ"), "application/octet-stream")},
    )
    assert bad.status_code == 400

    # Valid Arduino sketch indexed cleanly
    ino_content = b"const int trigPin = 9;\nvoid setup() { pinMode(trigPin, OUTPUT); }\n"
    ok = client.post(
        "/api/documents/upload",
        files={"file": ("../evil/barrier_gate.ino", io.BytesIO(ino_content), "text/plain")},
    )
    assert ok.status_code == 200
    doc = ok.json()["document"]
    assert doc["original_name"] == "barrier_gate.ino"  # path traversal stripped
    assert doc["parse_status"] == "indexed"
    assert doc["char_count"] == len(ino_content)

    # PDF honestly reports parser_required instead of fake extraction
    pdf = client.post(
        "/api/documents/upload",
        files={"file": ("notes.pdf", io.BytesIO(b"%PDF-1.4 fake"), "application/pdf")},
    )
    assert pdf.status_code == 200
    assert pdf.json()["document"]["parse_status"] == "parser_required"

    assert client.delete(f"/api/documents/{doc['id']}").status_code == 200


def test_tasks_quick_add_and_toggle(client):
    res = client.post("/api/tasks/quick-add", json={"command": "ULTRON, remind me to practise Python tomorrow"})
    assert res.status_code == 200
    task = res.json()["task"]
    assert "practise python" in task["title"].lower()
    assert task["due_date"] is not None
    assert task["reminder_channel"] == "dashboard_only"

    toggled = client.patch(f"/api/tasks/{task['id']}", json={"completed": True})
    assert toggled.status_code == 200
    assert toggled.json()["task"]["completed"] is True


def test_settings_and_emergency_stop(client):
    upd = client.patch("/api/settings", json={"voice_profile": "command", "low_perf_mode": False})
    assert upd.status_code == 200
    assert upd.json()["settings"]["voice_profile"] == "command"
    assert upd.json()["settings"]["low_perf_mode"] is False

    stop = client.post("/api/tools/emergency-stop", json={"active": True})
    assert stop.status_code == 200
    assert stop.json()["emergency_stop"] is True

    tools = client.get("/api/tools").json()
    assert tools["emergency_stop"] is True
    assert tools["shell_access"] is False
    assert all(not t["runtime_enabled"] for t in tools["tools"])

    act = client.get("/api/activity").json()["events"]
    assert any(e["event_type"] == "security.emergency_stop" for e in act)


def test_owner_passphrase_lock_flow(client):
    # Initially local loopback mode
    status0 = client.get("/api/auth/status").json()
    assert status0["passphrase_configured"] is False
    assert status0["mode"] == "local_loopback"

    # Set passphrase
    setup = client.post("/api/auth/setup", json={"passphrase": "UltraStrongPassword#2030"})
    assert setup.status_code == 200

    # Logout locks access
    client.post("/api/auth/logout")
    assert client.get("/api/memory").status_code == 401

    # Wrong passphrase rejected
    bad_login = client.post("/api/auth/login", json={"passphrase": "wrong"})
    assert bad_login.status_code == 401

    # Correct passphrase unlocks
    good_login = client.post("/api/auth/login", json={"passphrase": "UltraStrongPassword#2030"})
    assert good_login.status_code == 200
    assert client.get("/api/memory").status_code == 200

    # Revoke invalidates current session
    client.post("/api/auth/revoke-all")
    assert client.get("/api/memory").status_code == 401
