"""Conversation and chat endpoints wired to memory retrieval and AI orchestrator."""

from __future__ import annotations

import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query

from ai.orchestrator import orchestrator
from backend.routes.auth import require_owner
from backend.schemas import ChatSendRequest, ConversationCreateRequest, ConversationUpdateRequest
from config.settings import settings
from database.db import db, utc_now_iso
from memory.service import retrieve_relevant_documents, retrieve_relevant_memories

router = APIRouter(prefix="/api", tags=["chat"])


def _row_to_conversation(row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "language": row["language"],
        "pinned": bool(row["pinned"]),
        "summary": row["summary"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _row_to_message(row) -> dict:
    return {
        "id": row["id"],
        "conversation_id": row["conversation_id"],
        "role": row["role"],
        "content": row["content"],
        "provider": row["provider"],
        "model": row["model"],
        "is_offline_core": bool(row["is_offline_core"]),
        "memories_used": json.loads(row["memories_used"] or "[]"),
        "docs_used": json.loads(row["docs_used"] or "[]"),
        "prompt_tokens": row["prompt_tokens"],
        "completion_tokens": row["completion_tokens"],
        "latency_ms": row["latency_ms"],
        "created_at": row["created_at"],
    }


@router.get("/conversations")
def list_conversations(q: str | None = Query(default=None, max_length=100), _owner=Depends(require_owner)) -> dict:
    with db.connect() as conn:
        if q and q.strip():
            like = f"%{q.strip()}%"
            rows = conn.execute(
                """
                SELECT DISTINCT c.* FROM conversations c
                LEFT JOIN messages m ON m.conversation_id = c.id
                WHERE c.title LIKE ? OR m.content LIKE ?
                ORDER BY c.pinned DESC, c.updated_at DESC
                LIMIT 60
                """,
                (like, like),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM conversations ORDER BY pinned DESC, updated_at DESC LIMIT 60"
            ).fetchall()
    return {"conversations": [_row_to_conversation(r) for r in rows]}


@router.post("/conversations")
def create_conversation(body: ConversationCreateRequest, _owner=Depends(require_owner)) -> dict:
    cid = str(uuid.uuid4())
    now = utc_now_iso()
    with db.connect() as conn:
        conn.execute(
            """
            INSERT INTO conversations (id, title, language, pinned, summary, created_at, updated_at)
            VALUES (?, ?, ?, 0, '', ?, ?)
            """,
            (cid, body.title.strip(), body.language.strip(), now, now),
        )
        row = conn.execute("SELECT * FROM conversations WHERE id = ?", (cid,)).fetchone()
    return {"conversation": _row_to_conversation(row)}


@router.patch("/conversations/{conversation_id}")
def update_conversation(
    conversation_id: str,
    body: ConversationUpdateRequest,
    _owner=Depends(require_owner),
) -> dict:
    with db.connect() as conn:
        existing = conn.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        title = body.title.strip() if body.title is not None else existing["title"]
        pinned = int(body.pinned) if body.pinned is not None else existing["pinned"]
        language = body.language.strip() if body.language is not None else existing["language"]
        conn.execute(
            "UPDATE conversations SET title = ?, pinned = ?, language = ?, updated_at = ? WHERE id = ?",
            (title, pinned, language, utc_now_iso(), conversation_id),
        )
        updated = conn.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
    return {"conversation": _row_to_conversation(updated)}


@router.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: str, _owner=Depends(require_owner)) -> dict:
    with db.connect() as conn:
        cur = conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"ok": True}


@router.get("/conversations/{conversation_id}/messages")
def get_messages(conversation_id: str, _owner=Depends(require_owner)) -> dict:
    with db.connect() as conn:
        conv = conn.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        rows = conn.execute(
            "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
            (conversation_id,),
        ).fetchall()
    return {
        "conversation": _row_to_conversation(conv),
        "messages": [_row_to_message(r) for r in rows],
    }


@router.delete("/conversations/{conversation_id}/messages/{message_id}")
def delete_message(conversation_id: str, message_id: str, _owner=Depends(require_owner)) -> dict:
    with db.connect() as conn:
        cur = conn.execute(
            "DELETE FROM messages WHERE id = ? AND conversation_id = ?",
            (message_id, conversation_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Message not found.")
    return {"ok": True}


@router.post("/chat")
def send_chat(body: ChatSendRequest, _owner=Depends(require_owner)) -> dict:
    text = body.message.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    now = utc_now_iso()
    language = (body.language or str(db.get_setting("preferred_language", "en") or "en")).lower()
    teaching_mode = bool(db.get_setting("teaching_mode", True))

    with db.connect() as conn:
        conversation_id = body.conversation_id
        if conversation_id:
            conv = conn.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
            if not conv:
                raise HTTPException(status_code=404, detail="Conversation not found.")
        else:
            conversation_id = str(uuid.uuid4())
            auto_title = (text[:48] + "...") if len(text) > 48 else text
            conn.execute(
                """
                INSERT INTO conversations (id, title, language, pinned, summary, created_at, updated_at)
                VALUES (?, ?, ?, 0, '', ?, ?)
                """,
                (conversation_id, auto_title, language, now, now),
            )
            conv = conn.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,)).fetchone()

        # Persist user message first
        user_msg_id = str(uuid.uuid4())
        conn.execute(
            """
            INSERT INTO messages (id, conversation_id, role, content, created_at)
            VALUES (?, ?, 'user', ?, ?)
            """,
            (user_msg_id, conversation_id, text, now),
        )

        # Rename starter untitled conversations automatically on first user message
        if conv["title"] == "New Conversation":
            new_title = (text[:48] + "...") if len(text) > 48 else text
            conn.execute("UPDATE conversations SET title = ? WHERE id = ?", (new_title, conversation_id))

        history_rows = conn.execute(
            """
            SELECT role, content FROM messages
            WHERE conversation_id = ? AND role IN ('user', 'assistant')
            ORDER BY created_at DESC LIMIT ?
            """,
            (conversation_id, settings.max_history_messages),
        ).fetchall()

    history = [{"role": r["role"], "content": r["content"]} for r in reversed(history_rows)]
    memories = retrieve_relevant_memories(text, limit=settings.max_context_memories)
    docs = retrieve_relevant_documents(text, limit=3)

    result, task_type, fallback_note = orchestrator.generate_reply(
        messages=history,
        memories=memories,
        docs=docs,
        language=language,
        teaching_mode=teaching_mode,
        override_provider=body.provider,
        override_model=body.model,
    )

    reply_id = str(uuid.uuid4())
    reply_ts = utc_now_iso()
    mem_refs = [m["title"] for m in memories]
    doc_refs = [d["name"] for d in docs]

    with db.connect() as conn:
        conn.execute(
            """
            INSERT INTO messages
            (id, conversation_id, role, content, provider, model, is_offline_core,
             memories_used, docs_used, prompt_tokens, completion_tokens, latency_ms, created_at)
            VALUES (?, ?, 'assistant', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                reply_id,
                conversation_id,
                result.text,
                result.provider,
                result.model,
                int(result.is_offline_core),
                json.dumps(mem_refs),
                json.dumps(doc_refs),
                result.prompt_tokens,
                result.completion_tokens,
                result.latency_ms,
                reply_ts,
            ),
        )
        conn.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (reply_ts, conversation_id))
        assistant_row = conn.execute("SELECT * FROM messages WHERE id = ?", (reply_id,)).fetchone()
        user_row = conn.execute("SELECT * FROM messages WHERE id = ?", (user_msg_id,)).fetchone()
        conv_row = conn.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,)).fetchone()

    db.log_activity(
        event_type="chat.reply",
        severity="info",
        actor="ultron",
        message=f"Responded via {result.provider}/{result.model} ({task_type}, {result.latency_ms} ms).",
        metadata={"conversation_id": conversation_id, "offline_core": result.is_offline_core},
    )

    return {
        "conversation": _row_to_conversation(conv_row),
        "user_message": _row_to_message(user_row),
        "assistant_message": _row_to_message(assistant_row),
        "task_type": task_type,
        "fallback_note": fallback_note,
    }
