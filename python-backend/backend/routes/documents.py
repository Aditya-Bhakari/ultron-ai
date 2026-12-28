"""Safe document upload, indexing (text/code), search, and deletion."""

from __future__ import annotations

import json
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile

from backend.routes.auth import require_owner
from config.settings import settings
from database.db import db, utc_now_iso
from security.sanitize import (
    SAFE_EXTENSIONS,
    TEXT_EXTRACTABLE_EXTENSIONS,
    clean_filename,
    safe_resolve_child,
)

router = APIRouter(prefix="/api/documents", tags=["documents"])

MAX_DOCX_XML_BYTES = 8 * 1024 * 1024  # Zip-bomb guard


def _extract_docx_text(path: Path) -> tuple[str, str]:
    """Pure-stdlib DOCX text extractor (zero extra packages, zip-bomb capped)."""
    try:
        with zipfile.ZipFile(path, "r") as zf:
            if "word/document.xml" not in zf.namelist():
                return "", "DOCX archive missing word/document.xml."
            info = zf.getinfo("word/document.xml")
            if info.file_size > MAX_DOCX_XML_BYTES:
                return "", "DOCX XML exceeds 8 MB safety extraction limit."
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        paragraphs: list[str] = []
        for p in root.iter(f"{ns}p"):
            runs = [t.text for t in p.iter(f"{ns}t") if t.text]
            if runs:
                paragraphs.append("".join(runs))
        text = "\n".join(paragraphs).replace("\x00", "")[:120_000]
        return text, "DOCX text extracted via stdlib XML parser and indexed for search/context."
    except Exception as exc:
        return "", f"Could not extract DOCX text safely: {exc}"


def _serialize_doc(row, include_preview: bool = False) -> dict:
    out = {
        "id": row["id"],
        "original_name": row["original_name"],
        "extension": row["extension"],
        "mime_type": row["mime_type"],
        "size_bytes": row["size_bytes"],
        "parse_status": row["parse_status"],
        "parse_note": row["parse_note"],
        "char_count": row["char_count"],
        "tags": json.loads(row["tags"] or "[]"),
        "created_at": row["created_at"],
    }
    if include_preview:
        out["preview"] = (row["extracted_text"] or "")[:2400]
    return out


@router.get("")
def list_documents(q: str | None = Query(default=None, max_length=100), _owner=Depends(require_owner)) -> dict:
    with db.connect() as conn:
        if q and q.strip():
            like = f"%{q.strip()}%"
            rows = conn.execute(
                """
                SELECT * FROM documents
                WHERE original_name LIKE ? OR extracted_text LIKE ?
                ORDER BY created_at DESC
                """,
                (like, like),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM documents ORDER BY created_at DESC").fetchall()
    return {"documents": [_serialize_doc(r, include_preview=False) for r in rows]}


@router.get("/{doc_id}")
def get_document(doc_id: str, _owner=Depends(require_owner)) -> dict:
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"document": _serialize_doc(row, include_preview=True)}


@router.post("/upload")
async def upload_document(file: UploadFile = File(...), _owner=Depends(require_owner)) -> dict:
    safe_name = clean_filename(file.filename or "upload.txt")
    ext = Path(safe_name).suffix.lower()
    if ext not in SAFE_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"File type '{ext or 'none'}' is not permitted. Allowed: {', '.join(sorted(SAFE_EXTENSIONS))}",
        )

    max_bytes = settings.max_upload_mb * 1024 * 1024
    raw_bytes = await file.read(max_bytes + 1)
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds {settings.max_upload_mb} MB safety limit.",
        )

    settings.documents_dir.mkdir(parents=True, exist_ok=True)
    doc_id = str(uuid.uuid4())
    stored_name = f"{doc_id}{ext}"
    target = safe_resolve_child(settings.documents_dir, stored_name)
    target.write_bytes(raw_bytes)

    if ext in TEXT_EXTRACTABLE_EXTENSIONS:
        extracted = raw_bytes.decode("utf-8", errors="replace").replace("\x00", "")[:120_000]
        parse_status = "indexed"
        parse_note = "Text extracted and indexed for local search and chat context."
    elif ext == ".docx":
        extracted, parse_note = _extract_docx_text(target)
        parse_status = "indexed" if extracted else "metadata_only"
    else:
        extracted = ""
        parse_status = "parser_required"
        parse_note = (
            f"Saved safely on disk, but {ext.upper()} text extraction requires optional "
            "package pypdf (kept uninstalled by default to stay lightweight on 2 GB RAM)."
        )

    now = utc_now_iso()
    with db.connect() as conn:
        conn.execute(
            """
            INSERT INTO documents
            (id, original_name, stored_name, extension, mime_type, size_bytes,
             parse_status, parse_note, extracted_text, char_count, tags, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '[]', ?)
            """,
            (
                doc_id,
                safe_name,
                stored_name,
                ext,
                (file.content_type or "application/octet-stream")[:80],
                len(raw_bytes),
                parse_status,
                parse_note,
                extracted,
                len(extracted),
                now,
            ),
        )
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()

    db.log_activity("documents.upload", f"Uploaded '{safe_name}' ({len(raw_bytes)} bytes, {parse_status}).")
    return {"document": _serialize_doc(row, include_preview=True)}


@router.delete("/{doc_id}")
def delete_document(doc_id: str, _owner=Depends(require_owner)) -> dict:
    with db.connect() as conn:
        row = conn.execute("SELECT original_name, stored_name FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Document not found.")
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    try:
        target = safe_resolve_child(settings.documents_dir, row["stored_name"])
        if target.is_file():
            target.unlink()
    except (ValueError, OSError):
        pass
    db.log_activity("documents.deleted", f"Deleted document '{row['original_name']}'.", severity="warn")
    return {"ok": True}
