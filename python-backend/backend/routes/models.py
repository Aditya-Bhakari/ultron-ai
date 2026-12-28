"""AI model provider status, selection, routing rules, test connection, and usage ledger."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ai.orchestrator import orchestrator
from backend.routes.auth import require_owner
from backend.schemas import ModelSelectionRequest, ModelTestRequest
from database.db import db

router = APIRouter(prefix="/api/models", tags=["models"])

ROUTING_RULES = [
    {"task": "Coding & Debugging", "preference": "Anthropic → Gemini → OpenAI → Offline Core"},
    {"task": "Complex Reasoning", "preference": "Anthropic → Gemini → OpenAI → Offline Core"},
    {"task": "Document Analysis", "preference": "Gemini → Anthropic → OpenAI → Offline Core"},
    {"task": "Vision (Phase 7)", "preference": "Gemini → OpenAI → Anthropic → Offline Core"},
    {"task": "General Conversation", "preference": "Gemini → OpenAI → Anthropic → Offline Core"},
]


@router.get("")
def get_models_overview(_owner=Depends(require_owner)) -> dict:
    with db.connect() as conn:
        usage_rows = conn.execute(
            "SELECT * FROM usage_logs ORDER BY created_at DESC LIMIT 30"
        ).fetchall()
        totals = conn.execute(
            """
            SELECT
                COUNT(*) AS requests,
                COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens,
                COALESCE(SUM(completion_tokens), 0) AS completion_tokens,
                COALESCE(SUM(total_tokens), 0) AS total_tokens,
                COALESCE(SUM(estimated_cost_usd), 0.0) AS estimated_cost_usd
            FROM usage_logs
            """
        ).fetchone()
        breakdown_rows = conn.execute(
            """
            SELECT
                provider,
                COUNT(*) AS requests,
                COALESCE(SUM(total_tokens), 0) AS total_tokens,
                COALESCE(SUM(estimated_cost_usd), 0.0) AS estimated_cost_usd
            FROM usage_logs
            GROUP BY provider
            ORDER BY requests DESC
            """
        ).fetchall()
    return {
        "selected_provider": db.get_setting("selected_provider", "auto"),
        "selected_model": db.get_setting("selected_model", ""),
        "fallback_provider": db.get_setting("fallback_provider", "local_core"),
        "providers": orchestrator.provider_statuses(),
        "routing_rules": ROUTING_RULES,
        "usage_totals": dict(totals),
        "provider_breakdown": [dict(r) for r in breakdown_rows],
        "recent_usage": [dict(r) for r in usage_rows],
    }


@router.put("/selection")
def update_model_selection(body: ModelSelectionRequest, _owner=Depends(require_owner)) -> dict:
    db.set_setting("selected_provider", body.selected_provider)
    db.set_setting("selected_model", body.selected_model.strip())
    db.set_setting("fallback_provider", body.fallback_provider)
    db.log_activity(
        event_type="models.selection_changed",
        severity="info",
        actor="owner",
        message=f"Model routing set to {body.selected_provider} ({body.selected_model or 'default'}), fallback={body.fallback_provider}.",
    )
    return {
        "ok": True,
        "selected_provider": body.selected_provider,
        "selected_model": body.selected_model.strip(),
        "fallback_provider": body.fallback_provider,
    }


@router.post("/test")
def test_provider_connection(body: ModelTestRequest, _owner=Depends(require_owner)) -> dict:
    res = orchestrator.test_provider(body.provider, model=body.model)
    db.log_activity(
        event_type="models.test",
        severity="info" if res.ok else "warn",
        actor="owner",
        message=f"Tested {res.provider}/{res.model}: {'OK' if res.ok else res.error[:120]}",
    )
    return {
        "ok": res.ok,
        "provider": res.provider,
        "model": res.model,
        "latency_ms": res.latency_ms,
        "message": res.text if res.ok else res.error,
        "is_offline_core": res.is_offline_core,
    }
