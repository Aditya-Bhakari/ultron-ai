"""Three-layer memory service: relevance-ranked retrieval and conflict detection.

Avoids dumping all memories into every AI prompt (token-efficient & low-RAM).
"""

from __future__ import annotations

import json
import re
from typing import Any

from database.db import db

STOP_WORDS = {
    "the", "and", "for", "that", "this", "with", "from", "what", "when", "where", "which",
    "have", "has", "had", "are", "was", "were", "will", "would", "can", "could", "should",
    "about", "into", "your", "mine", "how", "why", "tell", "give", "show", "help", "me",
    "my", "i", "is", "it", "to", "of", "in", "on", "a", "an", "ultron", "please",
}


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-zA-Z0-9\u0900-\u097F]+", (text or "").lower())
    return [t for t in tokens if len(t) > 1 and t not in STOP_WORDS]


def _serialize_memory(row: Any) -> dict:
    tags = []
    try:
        tags = json.loads(row["tags"] or "[]")
    except json.JSONDecodeError:
        tags = []
    return {
        "id": row["id"],
        "layer": row["layer"],
        "category": row["category"],
        "memory_key": row["memory_key"],
        "title": row["title"],
        "content": row["content"],
        "tags": tags,
        "confidence": row["confidence"],
        "source": row["source"],
        "pinned": bool(row["pinned"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def list_memories(layer: str | None = None, query: str | None = None) -> list[dict]:
    sql = "SELECT * FROM memories"
    params: list[Any] = []
    clauses: list[str] = []
    if layer and layer in {"profile", "long_term", "knowledge"}:
        clauses.append("layer = ?")
        params.append(layer)
    if query and query.strip():
        like = f"%{query.strip()}%"
        clauses.append("(title LIKE ? OR content LIKE ? OR category LIKE ? OR tags LIKE ?)")
        params.extend([like, like, like, like])
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY pinned DESC, updated_at DESC"
    with db.connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [_serialize_memory(r) for r in rows]


def retrieve_relevant_memories(query: str, limit: int = 6) -> list[dict]:
    """Rank memories by query token overlap + tags + pinned priority."""
    query_tokens = set(_tokenize(query))
    all_memories = list_memories()
    if not all_memories:
        return []

    scored: list[tuple[float, dict]] = []
    for mem in all_memories:
        score = 0.0
        if mem["pinned"]:
            score += 1.4
        if mem["confidence"] == "confirmed":
            score += 0.4

        if query_tokens:
            title_tokens = set(_tokenize(mem["title"]))
            cat_tokens = set(_tokenize(mem["category"]))
            tag_tokens = set(_tokenize(" ".join(mem["tags"])))
            content_tokens = set(_tokenize(mem["content"]))

            score += 4.0 * len(query_tokens & title_tokens)
            score += 3.0 * len(query_tokens & tag_tokens)
            score += 2.5 * len(query_tokens & cat_tokens)
            score += 1.2 * len(query_tokens & content_tokens)
        elif mem["pinned"]:
            score += 2.0

        if score > 0:
            scored.append((score, mem))

    scored.sort(key=lambda pair: (pair[0], pair[1]["pinned"]), reverse=True)
    # Always guarantee identity/hardware context if pinned matches were scarce
    results = [item for _, item in scored[:limit]]
    if not results:
        return [m for m in all_memories if m["pinned"]][:limit]
    return results


def retrieve_relevant_documents(query: str, limit: int = 3) -> list[dict]:
    """Return short relevant excerpts from indexed documents."""
    query_tokens = set(_tokenize(query))
    if not query_tokens:
        return []
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id, original_name, extracted_text, parse_status FROM documents WHERE parse_status = 'indexed'"
        ).fetchall()

    scored: list[tuple[float, dict]] = []
    for row in rows:
        text = row["extracted_text"] or ""
        if not text:
            continue
        name_tokens = set(_tokenize(row["original_name"]))
        body_tokens = set(_tokenize(text[:12000]))
        overlap = len(query_tokens & name_tokens) * 3.0 + len(query_tokens & body_tokens) * 1.0
        if overlap <= 0:
            continue
        # Extract excerpt around first matched token
        lower_text = text.lower()
        pos = 0
        for tok in query_tokens:
            idx = lower_text.find(tok)
            if idx != -1:
                pos = max(0, idx - 180)
                break
        excerpt = text[pos : pos + 900].strip()
        scored.append(
            (
                overlap,
                {
                    "id": row["id"],
                    "name": row["original_name"],
                    "excerpt": excerpt,
                },
            )
        )

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [doc for _, doc in scored[:limit]]


def detect_memory_conflicts() -> list[dict]:
    """Find memories sharing the same memory_key or duplicate normalized titles with differing content."""
    memories = list_memories()
    by_key: dict[str, list[dict]] = {}
    by_title: dict[str, list[dict]] = {}
    conflicts: list[dict] = []

    for m in memories:
        key = (m.get("memory_key") or "").strip().lower()
        if key:
            by_key.setdefault(key, []).append(m)
        title_norm = re.sub(r"\s+", " ", (m.get("title") or "").strip().lower())
        if title_norm:
            by_title.setdefault(title_norm, []).append(m)

    seen_pairs: set[tuple[str, str]] = set()
    for group_type, groups in [("same_key", by_key), ("duplicate_title", by_title)]:
        for key, items in groups.items():
            if len(items) < 2:
                continue
            unique_contents = {i["content"].strip().lower() for i in items}
            if len(unique_contents) > 1:
                ids = tuple(sorted(i["id"] for i in items))
                if ids not in seen_pairs:
                    seen_pairs.add(ids)
                    conflicts.append(
                        {
                            "reason": group_type,
                            "key": key,
                            "count": len(items),
                            "memory_ids": [i["id"] for i in items],
                            "titles": [i["title"] for i in items],
                        }
                    )
    return conflicts
