"""Tasks and local dashboard reminders (transparently labeled dashboard_only)."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException

from backend.routes.auth import require_owner
from backend.schemas import TaskCreateRequest, TaskQuickAddRequest, TaskUpdateRequest
from database.db import db, utc_now_iso

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


def _serialize_task(row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "notes": row["notes"],
        "category": row["category"],
        "priority": row["priority"],
        "due_date": row["due_date"],
        "reminder_at": row["reminder_at"],
        "reminder_channel": row["reminder_channel"],
        "completed": bool(row["completed"]),
        "project_id": row["project_id"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _parse_natural_task(command: str) -> tuple[str, str | None, str, str]:
    raw = command.strip()
    low = raw.lower()
    due_date: str | None = None
    now_ist = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    if "tomorrow" in low or "उद्या" in raw or "कल" in raw:
        due_date = (now_ist + timedelta(days=1)).strftime("%Y-%m-%d")
    elif "today" in low or "आज" in raw:
        due_date = now_ist.strftime("%Y-%m-%d")

    priority = "high" if any(k in low for k in ["urgent", "important", "high priority", "asap"]) else "normal"
    category = "Learning" if any(k in low for k in ["python", "study", "practise", "practice", "german", "c "]) else "General"
    title = re.sub(
        r"(?i)^(ultron[,\s]*)?(remind me to|add task|todo|task:?)\s+",
        "",
        raw,
    )
    title = re.sub(r"(?i)\s+(tomorrow|today|urgent|high priority)\.?$", "", title).strip(" .")
    return (title or raw)[:200], due_date, category, priority


@router.get("")
def list_tasks(_owner=Depends(require_owner)) -> dict:
    with db.connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM tasks
            ORDER BY completed ASC,
                     CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END,
                     created_at DESC
            """
        ).fetchall()
    tasks = [_serialize_task(r) for r in rows]
    today_ist = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d")
    by_category: dict[str, int] = {}
    for t in tasks:
        if not t["completed"]:
            by_category[t["category"]] = by_category.get(t["category"], 0) + 1
    stats = {
        "total": len(tasks),
        "open": sum(1 for t in tasks if not t["completed"]),
        "completed": sum(1 for t in tasks if t["completed"]),
        "high_priority_open": sum(1 for t in tasks if not t["completed"] and t["priority"] == "high"),
        "due_today_open": sum(1 for t in tasks if not t["completed"] and t["due_date"] == today_ist),
        "by_category": by_category,
    }
    return {
        "tasks": tasks,
        "stats": stats,
        "reminder_notice": "Reminders are stored in ULTRON's dashboard SQLite DB (no OS background push daemon active yet).",
    }


@router.post("")
def create_task(body: TaskCreateRequest, _owner=Depends(require_owner)) -> dict:
    tid = str(uuid.uuid4())
    now = utc_now_iso()
    with db.connect() as conn:
        conn.execute(
            """
            INSERT INTO tasks
            (id, title, notes, category, priority, due_date, reminder_at,
             reminder_channel, completed, project_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'dashboard_only', 0, ?, ?, ?)
            """,
            (
                tid,
                body.title.strip(),
                body.notes.strip(),
                body.category.strip(),
                body.priority,
                body.due_date,
                body.due_date,
                body.project_id,
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (tid,)).fetchone()
    db.log_activity("task.created", f"Created task '{body.title.strip()}'.")
    return {"task": _serialize_task(row)}


@router.post("/quick-add")
def quick_add_task(body: TaskQuickAddRequest, _owner=Depends(require_owner)) -> dict:
    title, due_date, category, priority = _parse_natural_task(body.command)
    req = TaskCreateRequest(title=title, category=category, priority=priority, due_date=due_date)
    return create_task(req, _owner)


@router.patch("/{task_id}")
def update_task(task_id: str, body: TaskUpdateRequest, _owner=Depends(require_owner)) -> dict:
    with db.connect() as conn:
        existing = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Task not found.")
        conn.execute(
            """
            UPDATE tasks
            SET title = ?, notes = ?, category = ?, priority = ?, due_date = ?, completed = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                body.title.strip() if body.title is not None else existing["title"],
                body.notes.strip() if body.notes is not None else existing["notes"],
                body.category.strip() if body.category is not None else existing["category"],
                body.priority if body.priority is not None else existing["priority"],
                body.due_date if body.due_date is not None else existing["due_date"],
                int(body.completed) if body.completed is not None else existing["completed"],
                utc_now_iso(),
                task_id,
            ),
        )
        updated = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return {"task": _serialize_task(updated)}


@router.delete("/{task_id}")
def delete_task(task_id: str, _owner=Depends(require_owner)) -> dict:
    with db.connect() as conn:
        cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Task not found.")
    return {"ok": True}
