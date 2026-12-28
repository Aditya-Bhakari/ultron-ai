"""System health, hardware telemetry, settings, voice profiles, tools, and audit logs."""

from __future__ import annotations

import json
import platform
import shutil
import time
import urllib.parse
import urllib.request
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query

from ai.orchestrator import orchestrator
from backend.routes.auth import require_owner
from backend.schemas import EmergencyStopRequest, SettingsUpdateRequest
from config.settings import settings
from database.db import db, utc_now_iso
from memory.service import list_memories
from security.auth import is_passphrase_configured
from tools.registry import is_emergency_stop_active, list_tools_status, set_emergency_stop
from voice.profiles import get_voice_profiles

router = APIRouter(prefix="/api", tags=["system"])
SERVER_STARTED = time.monotonic()


def _process_rss_mb() -> float | None:
    status_path = Path("/proc/self/status")
    if status_path.is_file():
        try:
            for line in status_path.read_text(encoding="utf-8").splitlines():
                if line.startswith("VmRSS:"):
                    kb = int(line.split()[1])
                    return round(kb / 1024, 1)
        except Exception:
            return None
    return None


@router.get("/health")
def health() -> dict:
    return {
        "status": "online",
        "assistant": settings.app_name,
        "version": settings.app_version,
        "uptime_seconds": int(time.monotonic() - SERVER_STARTED),
    }


@router.get("/system/status")
def system_status(_owner=Depends(require_owner)) -> dict:
    disk = shutil.disk_usage(str(db.db_path.parent))
    with db.connect() as conn:
        counts = {
            "conversations": conn.execute("SELECT COUNT(*) AS c FROM conversations").fetchone()["c"],
            "messages": conn.execute("SELECT COUNT(*) AS c FROM messages").fetchone()["c"],
            "memories": conn.execute("SELECT COUNT(*) AS c FROM memories").fetchone()["c"],
            "projects": conn.execute("SELECT COUNT(*) AS c FROM projects").fetchone()["c"],
            "documents": conn.execute("SELECT COUNT(*) AS c FROM documents").fetchone()["c"],
            "open_tasks": conn.execute("SELECT COUNT(*) AS c FROM tasks WHERE completed = 0").fetchone()["c"],
        }
        top_task_row = conn.execute(
            """
            SELECT id, title, priority, due_date FROM tasks
            WHERE completed = 0
            ORDER BY CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END, created_at ASC
            LIMIT 1
            """
        ).fetchone()

    providers = orchestrator.provider_statuses()
    active_cloud = [p["id"] for p in providers if p["is_cloud_llm"] and p["configured"]]
    route_provider, route_model = orchestrator.choose_route("general")

    return {
        "assistant": "ULTRON",
        "owner": "Aditya Rajendra Bhakari",
        "version": settings.app_version,
        "uptime_seconds": int(time.monotonic() - SERVER_STARTED),
        "active_route": {
            "provider": route_provider,
            "model": route_model,
            "is_offline_core": route_provider == "local_core",
            "cloud_providers_configured": active_cloud,
        },
        "current_task": dict(top_task_row) if top_task_row else None,
        "host": {
            "os": f"{platform.system()} {platform.release()}",
            "python": platform.python_version(),
            "backend_rss_mb": _process_rss_mb(),
            "db_size_kb": round(db.size_bytes() / 1024, 1),
            "disk_free_gb": round(disk.free / (1024**3), 1),
            "reported_owner_laptop": "Micromax Canvas Lapbook L1160 (~2 GB RAM, ~30 GB storage)",
        },
        "security": {
            "passphrase_configured": is_passphrase_configured(),
            "loopback_default": settings.host in {"127.0.0.1", "localhost"},
            "csp_active": True,
            "shell_access": False,
            "keys_server_side_only": True,
            "emergency_stop": is_emergency_stop_active(),
        },
        "counts": counts,
        "emergency_stop": is_emergency_stop_active(),
        "weather_configured": bool(settings.openweather_api_key),
        "weather_city": settings.weather_city if settings.openweather_api_key else None,
        "timestamp_utc": utc_now_iso(),
    }


@router.get("/system/weather")
def get_weather(_owner=Depends(require_owner)) -> dict:
    if not settings.openweather_api_key:
        return {
            "configured": False,
            "message": "Set ULTRON_OPENWEATHER_API_KEY in backend .env to display live weather.",
        }
    city = urllib.parse.quote(settings.weather_city or "YourCity")
    key = urllib.parse.quote(settings.openweather_api_key)
    url = f"https://api.openweathermap.org/data/2.5/weather?q={city}&units=metric&appid={key}"
    try:
        with urllib.request.urlopen(url, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return {
            "configured": True,
            "city": data.get("name", settings.weather_city),
            "temp_c": round(float(data["main"]["temp"]), 1),
            "condition": data["weather"][0]["description"].title(),
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Weather fetch failed: {exc}")


@router.get("/settings")
def get_settings(_owner=Depends(require_owner)) -> dict:
    return {
        "settings": {
            "low_perf_mode": bool(db.get_setting("low_perf_mode", settings.low_perf_default)),
            "plasma_static_mode": bool(db.get_setting("plasma_static_mode", False)),
            "auto_speak": bool(db.get_setting("auto_speak", False)),
            "teaching_mode": bool(db.get_setting("teaching_mode", True)),
            "preferred_language": str(db.get_setting("preferred_language", "en")),
            "voice_profile": str(db.get_setting("voice_profile", "professional")),
            "voice_rate": float(db.get_setting("voice_rate", 1.0)),
            "voice_volume": float(db.get_setting("voice_volume", 0.92)),
            "voice_muted": bool(db.get_setting("voice_muted", False)),
            "voice_name": str(db.get_setting("voice_name", "")),
            "plasma_intensity": float(db.get_setting("plasma_intensity", 1.0)),
        },
        "voice_profiles": get_voice_profiles(),
    }


@router.patch("/settings")
def update_settings(body: SettingsUpdateRequest, _owner=Depends(require_owner)) -> dict:
    updates = body.model_dump(exclude_none=True)
    for key, val in updates.items():
        db.set_setting(key, val)
    if updates:
        db.log_activity("settings.updated", f"Updated preferences: {', '.join(sorted(updates.keys()))}.")
    return get_settings(_owner)


@router.get("/tools")
def get_tools(_owner=Depends(require_owner)) -> dict:
    return list_tools_status()


@router.post("/tools/emergency-stop")
def toggle_emergency_stop(body: EmergencyStopRequest, _owner=Depends(require_owner)) -> dict:
    state = set_emergency_stop(body.active, actor="owner")
    return {"ok": True, "emergency_stop": state}


@router.get("/activity")
def get_activity(
    severity: str | None = Query(default=None),
    _owner=Depends(require_owner),
) -> dict:
    with db.connect() as conn:
        if severity and severity in {"info", "warn", "error", "security"}:
            rows = conn.execute(
                "SELECT * FROM activity_logs WHERE severity = ? ORDER BY created_at DESC LIMIT 100",
                (severity,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM activity_logs ORDER BY created_at DESC LIMIT 100"
            ).fetchall()
    return {"events": [dict(r) for r in rows]}


@router.delete("/conversations")
def clear_all_conversations(_owner=Depends(require_owner)) -> dict:
    with db.connect() as conn:
        count = conn.execute("SELECT COUNT(*) AS c FROM conversations").fetchone()["c"]
        conn.execute("DELETE FROM conversations")
    db.log_activity(
        event_type="privacy.history_cleared",
        severity="security",
        actor="owner",
        message=f"Owner cleared all {count} conversation(s).",
    )
    return {"ok": True, "deleted": count}


@router.get("/export/backup")
def export_backup(_owner=Depends(require_owner)) -> dict:
    """Export non-secret owner data for backup (never exports credentials or hashes)."""
    with db.connect() as conn:
        convs = [dict(r) for r in conn.execute("SELECT * FROM conversations").fetchall()]
        msgs = [dict(r) for r in conn.execute("SELECT * FROM messages").fetchall()]
        projects = [dict(r) for r in conn.execute("SELECT * FROM projects").fetchall()]
        tasks = [dict(r) for r in conn.execute("SELECT * FROM tasks").fetchall()]
        docs = [
            dict(r)
            for r in conn.execute(
                "SELECT id, original_name, extension, size_bytes, parse_status, created_at FROM documents"
            ).fetchall()
        ]
    return {
        "exported_at": utc_now_iso(),
        "assistant": "ULTRON",
        "owner": "Aditya Rajendra Bhakari",
        "note": "No API keys or password hashes are included in this export.",
        "memories": list_memories(),
        "projects": projects,
        "tasks": tasks,
        "conversations": convs,
        "messages": msgs,
        "documents_metadata": docs,
    }
