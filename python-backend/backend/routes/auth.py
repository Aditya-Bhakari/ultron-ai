"""Authentication routes and owner session dependency."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response

from backend.schemas import PassphraseLoginRequest, PassphraseSetupRequest
from config.settings import settings
from database.db import db
from security.auth import (
    SESSION_COOKIE_NAME,
    auth_is_enforced,
    authenticate_passphrase,
    create_session_token,
    invalidate_all_sessions,
    is_passphrase_configured,
    set_owner_passphrase,
    verify_session_token,
)

from security.ratelimit import SlidingWindowRateLimiter

router = APIRouter(prefix="/api/auth", tags=["auth"])
_login_limiter = SlidingWindowRateLimiter(limit_per_minute=5)


def _get_session_from_request(request: Request) -> dict | None:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
    return verify_session_token(token)


def require_owner(request: Request) -> dict:
    """Allow local loopback access only until a passphrase is set or auth_required=true."""
    session = _get_session_from_request(request)
    if session:
        return session
    if not auth_is_enforced():
        return {"sub": "local_loopback_owner", "name": "Aditya Rajendra Bhakari", "mode": "local_loopback"}
    raise HTTPException(status_code=401, detail="Owner authentication required. Please unlock ULTRON.")


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.is_production,
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )


@router.get("/status")
def auth_status(request: Request) -> dict:
    configured = is_passphrase_configured()
    enforced = auth_is_enforced()
    session = _get_session_from_request(request)
    return {
        "passphrase_configured": configured,
        "auth_enforced": enforced,
        "authenticated": bool(session) or (not enforced),
        "mode": "authenticated" if session else ("local_loopback" if not enforced else "locked"),
        "owner_name": "Aditya Rajendra Bhakari",
        "warning": (
            ""
            if configured
            else "Running in Local Loopback Mode (no owner passphrase configured yet)."
        ),
    }


@router.post("/setup")
def setup_passphrase(body: PassphraseSetupRequest, request: Request, response: Response) -> dict:
    if is_passphrase_configured():
        require_owner(request)
    set_owner_passphrase(body.passphrase)
    token = create_session_token()
    _set_session_cookie(response, token)
    db.log_activity(
        event_type="security.passphrase_set",
        severity="security",
        actor="owner",
        message="Owner passphrase configured and previous sessions invalidated.",
    )
    return {"ok": True, "message": "Owner passphrase configured. Session secured."}


@router.post("/login")
def login(body: PassphraseLoginRequest, request: Request, response: Response) -> dict:
    client_ip = request.client.host if request.client else "local"
    allowed, retry_after = _login_limiter.allow(client_ip)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"Too many login attempts. Please wait {retry_after}s before retrying.",
        )
    if not is_passphrase_configured():
        raise HTTPException(status_code=400, detail="No owner passphrase is configured yet.")
    if not authenticate_passphrase(body.passphrase):
        db.log_activity(
            event_type="security.login_failed",
            severity="security",
            actor="unknown",
            message="Failed owner passphrase login attempt.",
        )
        raise HTTPException(status_code=401, detail="Invalid owner passphrase.")
    token = create_session_token()
    _set_session_cookie(response, token)
    db.log_activity(
        event_type="security.login_ok",
        severity="info",
        actor="owner",
        message="Owner unlocked ULTRON session.",
    )
    return {"ok": True, "owner_name": "Aditya Rajendra Bhakari"}


@router.post("/logout")
def logout(response: Response) -> dict:
    response.delete_cookie(SESSION_COOKIE_NAME, path="/")
    db.log_activity(
        event_type="security.logout",
        severity="info",
        actor="owner",
        message="Owner signed out of current session.",
    )
    return {"ok": True}


@router.post("/revoke-all")
def revoke_all(request: Request, response: Response) -> dict:
    require_owner(request)
    invalidate_all_sessions()
    response.delete_cookie(SESSION_COOKIE_NAME, path="/")
    db.log_activity(
        event_type="security.sessions_revoked",
        severity="security",
        actor="owner",
        message="All active sessions terminated by owner.",
    )
    return {"ok": True, "message": "All active sessions revoked."}
