"""Project registry routes (CosmoSpend, System Tracker, Automatic Barrier Gate + custom)."""

from __future__ import annotations

import json
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException

from backend.routes.auth import require_owner
from backend.schemas import ProjectCreateRequest, ProjectUpdateRequest
from database.db import db, utc_now_iso

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _serialize_project(row) -> dict:
    return {
        "id": row["id"],
        "slug": row["slug"],
        "name": row["name"],
        "category": row["category"],
        "status": row["status"],
        "description": row["description"],
        "tech_stack": json.loads(row["tech_stack"] or "[]"),
        "features": json.loads(row["features"] or "[]"),
        "planned_improvements": json.loads(row["planned_improvements"] or "[]"),
        "inspection_note": row["inspection_note"],
        "progress": row["progress"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


@router.get("")
def list_projects(_owner=Depends(require_owner)) -> dict:
    with db.connect() as conn:
        rows = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
    return {"projects": [_serialize_project(r) for r in rows]}


@router.post("")
def create_project(body: ProjectCreateRequest, _owner=Depends(require_owner)) -> dict:
    pid = str(uuid.uuid4())
    slug_base = re.sub(r"[^a-z0-9]+", "-", body.name.lower()).strip("-") or "project"
    slug = f"{slug_base}-{pid[:6]}"
    now = utc_now_iso()
    with db.connect() as conn:
        conn.execute(
            """
            INSERT INTO projects
            (id, slug, name, category, status, description, tech_stack, features,
             planned_improvements, inspection_note, progress, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pid,
                slug,
                body.name.strip(),
                body.category.strip(),
                body.status.strip(),
                body.description.strip(),
                json.dumps(body.tech_stack),
                json.dumps(body.features),
                json.dumps(body.planned_improvements),
                body.inspection_note.strip(),
                body.progress,
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()
    db.log_activity("project.created", f"Added project '{body.name.strip()}'.")
    return {"project": _serialize_project(row)}


@router.patch("/{project_id}")
def update_project(project_id: str, body: ProjectUpdateRequest, _owner=Depends(require_owner)) -> dict:
    with db.connect() as conn:
        existing = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Project not found.")
        conn.execute(
            """
            UPDATE projects
            SET name = ?, category = ?, status = ?, description = ?, tech_stack = ?,
                features = ?, planned_improvements = ?, inspection_note = ?, progress = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                body.name.strip() if body.name is not None else existing["name"],
                body.category.strip() if body.category is not None else existing["category"],
                body.status.strip() if body.status is not None else existing["status"],
                body.description.strip() if body.description is not None else existing["description"],
                json.dumps(body.tech_stack) if body.tech_stack is not None else existing["tech_stack"],
                json.dumps(body.features) if body.features is not None else existing["features"],
                json.dumps(body.planned_improvements) if body.planned_improvements is not None else existing["planned_improvements"],
                body.inspection_note.strip() if body.inspection_note is not None else existing["inspection_note"],
                body.progress if body.progress is not None else existing["progress"],
                utc_now_iso(),
                project_id,
            ),
        )
        updated = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    db.log_activity("project.updated", f"Updated project '{updated['name']}'.")
    return {"project": _serialize_project(updated)}


@router.delete("/{project_id}")
def delete_project(project_id: str, _owner=Depends(require_owner)) -> dict:
    with db.connect() as conn:
        cur = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Project not found.")
    return {"ok": True}
