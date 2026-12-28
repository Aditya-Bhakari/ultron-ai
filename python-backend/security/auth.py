"""Owner passphrase hashing (scrypt) and HMAC-SHA256 session tokens."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

from config.settings import settings
from database.db import db, utc_now_iso

SESSION_COOKIE_NAME = "ultron_session"


def _b64_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def hash_passphrase(passphrase: str, salt_hex: str | None = None) -> tuple[str, str]:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    derived = hashlib.scrypt(
        passphrase.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return derived.hex(), salt.hex()


def verify_passphrase(passphrase: str, expected_hash_hex: str, salt_hex: str) -> bool:
    candidate_hex, _ = hash_passphrase(passphrase, salt_hex=salt_hex)
    return hmac.compare_digest(candidate_hex, expected_hash_hex)


def is_passphrase_configured() -> bool:
    with db.connect() as conn:
        row = conn.execute("SELECT id FROM owner_auth WHERE id = 1").fetchone()
    return row is not None


def set_owner_passphrase(passphrase: str) -> None:
    digest_hex, salt_hex = hash_passphrase(passphrase)
    now = utc_now_iso()
    with db.connect() as conn:
        conn.execute(
            """
            INSERT INTO owner_auth (id, passphrase_hash, salt_hex, created_at, updated_at)
            VALUES (1, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                passphrase_hash = excluded.passphrase_hash,
                salt_hex = excluded.salt_hex,
                updated_at = excluded.updated_at
            """,
            (digest_hex, salt_hex, now, now),
        )
    # Rotating passphrase invalidates older tokens via auth version bump
    current_ver = int(db.get_setting("session_version", 1) or 1)
    db.set_setting("session_version", current_ver + 1)


def authenticate_passphrase(passphrase: str) -> bool:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT passphrase_hash, salt_hex FROM owner_auth WHERE id = 1"
        ).fetchone()
    if not row:
        return False
    return verify_passphrase(passphrase, row["passphrase_hash"], row["salt_hex"])


def invalidate_all_sessions() -> None:
    current_ver = int(db.get_setting("session_version", 1) or 1)
    db.set_setting("session_version", current_ver + 1)


def create_session_token(owner_name: str = "Aditya Rajendra Bhakari") -> str:
    now = int(time.time())
    session_ver = int(db.get_setting("session_version", 1) or 1)
    payload: dict[str, Any] = {
        "sub": "owner",
        "name": owner_name,
        "ver": session_ver,
        "iat": now,
        "exp": now + settings.session_ttl_hours * 3600,
        "jti": secrets.token_hex(8),
    }
    encoded_payload = _b64_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signature = hmac.new(
        settings.secret_key.encode("utf-8"),
        encoded_payload.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{encoded_payload}.{_b64_encode(signature)}"


def verify_session_token(token: str | None) -> dict[str, Any] | None:
    if not token or "." not in token:
        return None
    parts = token.split(".")
    if len(parts) != 2:
        return None
    encoded_payload, encoded_sig = parts
    expected_sig = hmac.new(
        settings.secret_key.encode("utf-8"),
        encoded_payload.encode("ascii"),
        hashlib.sha256,
    ).digest()
    try:
        actual_sig = _b64_decode(encoded_sig)
    except Exception:
        return None
    if not hmac.compare_digest(actual_sig, expected_sig):
        return None
    try:
        payload = json.loads(_b64_decode(encoded_payload).decode("utf-8"))
    except Exception:
        return None
    if not isinstance(payload, dict):
        return None
    if int(payload.get("exp", 0)) < int(time.time()):
        return None
    current_ver = int(db.get_setting("session_version", 1) or 1)
    if int(payload.get("ver", -1)) != current_ver:
        return None
    return payload


def auth_is_enforced() -> bool:
    return settings.auth_required or is_passphrase_configured()
