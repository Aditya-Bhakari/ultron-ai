"""Three-layer memory CRUD, conflict detection, secret guard, and JSON export."""

from __future__ import annotations

import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.routes.auth import require_owner
from backend.schemas import MemoryCreateRequest, MemoryUpdateRequest
from database.db import db, utc_now_iso
from memory.service import detect_memory_conflicts, list_memories
from security.sanitize import detect_secret_like_content

router = APIRouter(prefix="/api/memory", tags=["memory"])


@router.get("")
def get_memories(
    layer: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    _owner=Depends(require_owner),
) -> dict:
    items = list_memories(layer=layer, query=q)
    conflicts = detect_memory_conflicts()
    counts = {"profile": 0, "long_term": 0, "knowledge": 0}
    with db.connect() as conn:
        for row in conn.execute("SELECT layer, COUNT(*) AS c FROM memories GROUP BY layer").fetchall():
            counts[row["layer"]] = row["c"]
    return {
        "memories": items,
        "counts": counts,
        "conflicts": conflicts,
    }


@router.post("")
def create_memory(body: MemoryCreateRequest, _owner=Depends(require_owner)) -> dict:
    if detect_secret_like_content(body.content) or detect_secret_like_content(body.title):
        raise HTTPException(
            status_code=400,
            detail="Refused to store potential API key, token, or password inside ordinary memory. Use .env instead.",
        )
    mid = str(uuid.uuid4())
    now = utc_now_iso()
    clean_tags = [t.strip().lower()[:32] for t in body.tags if t.strip()]
    with db.connect() as conn:
        conn.execute(
            """
            INSERT INTO memories
            (id, layer, category, memory_key, title, content, tags, confidence, source, pinned, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'owner', ?, ?, ?)
            """,
            (
                mid,
                body.layer,
                body.category.strip(),
                body.memory_key.strip().lower(),
                body.title.strip(),
                body.content.strip(),
                json.dumps(clean_tags),
                body.confidence,
                int(body.pinned),
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM memories WHERE id = ?", (mid,)).fetchone()
    db.log_activity("memory.created", f"Saved memory '{body.title.strip()}' ({body.layer}).")
    return {
        "memory": {
            **dict(row),
            "tags": clean_tags,
            "pinned": bool(row["pinned"]),
        }
    }


@router.patch("/{memory_id}")
def update_memory(memory_id: str, body: MemoryUpdateRequest, _owner=Depends(require_owner)) -> dict:
    with db.connect() as conn:
        existing = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Memory not found.")
        new_title = body.title.strip() if body.title is not None else existing["title"]
        new_content = body.content.strip() if body.content is not None else existing["content"]
        if detect_secret_like_content(new_content) or detect_secret_like_content(new_title):
            raise HTTPException(
                status_code=400,
                detail="Refused to store potential API key, token, or password inside ordinary memory.",
            )
        new_layer = body.layer or existing["layer"]
        new_cat = body.category.strip() if body.category is not None else existing["category"]
        new_key = body.memory_key.strip().lower() if body.memory_key is not None else existing["memory_key"]
        new_tags = (
            [t.strip().lower()[:32] for t in body.tags if t.strip()]
            if body.tags is not None
            else json.loads(existing["tags"] or "[]")
        )
        new_conf = body.confidence or existing["confidence"]
        new_pinned = int(body.pinned) if body.pinned is not None else existing["pinned"]
        conn.execute(
            """
            UPDATE memories
            SET layer = ?, category = ?, memory_key = ?, title = ?, content = ?,
                tags = ?, confidence = ?, pinned = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_layer, new_cat, new_key, new_title, new_content, json.dumps(new_tags), new_conf, new_pinned, utc_now_iso(), memory_id),
        )
        updated = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
    db.log_activity("memory.updated", f"Updated memory '{new_title}'.")
    return {"memory": {**dict(updated), "tags": new_tags, "pinned": bool(updated["pinned"])}}


@router.delete("/{memory_id}")
def delete_memory(memory_id: str, _owner=Depends(require_owner)) -> dict:
    with db.connect() as conn:
        existing = conn.execute("SELECT title FROM memories WHERE id = ?", (memory_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Memory not found.")
        conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
    db.log_activity("memory.deleted", f"Deleted memory '{existing['title']}'.", severity="warn")
    return {"ok": True}


@router.get("/export")
def export_memories(_owner=Depends(require_owner)) -> dict:
    return {
        "exported_at": utc_now_iso(),
        "owner": "Aditya Rajendra Bhakari",
        "memories": list_memories(),
        "conflicts": detect_memory_conflicts(),
    }
