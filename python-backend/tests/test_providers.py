"""Tests for AI orchestrator routing, unconfigured states, and fallback behavior."""

from __future__ import annotations

from ai.orchestrator import classify_task, orchestrator
from ai.providers.base import ProviderResult
from config.settings import settings


def test_task_classification():
    assert classify_task("Debug this Python loop error") == "coding"
    assert classify_task("Design an architecture plan and compare tradeoffs") == "reasoning"
    assert classify_task("Summarize this PDF document notes") == "document_analysis"
    assert classify_task("Analyze this screenshot diagram") == "vision"
    assert classify_task("Good morning ULTRON") == "general"


def test_unconfigured_providers_report_honestly(client):
    for pid in ["gemini", "openai", "anthropic"]:
        res = client.post("/api/models/test", json={"provider": pid})
        assert res.status_code == 200
        assert res.json()["ok"] is False
        assert "not set" in res.json()["message"].lower()


def test_auto_routing_falls_back_to_local_core_without_keys(client):
    pid, model = orchestrator.choose_route("coding")
    assert pid == "local_core"
    assert model == "ultron-local-core-v1"


def test_configured_provider_failure_falls_back_transparently(client, monkeypatch):
    settings.gemini_api_key = "fake-test-key"

    def fake_fail(*_args, **_kwargs):
        return ProviderResult(ok=False, provider="gemini", model="gemini-2.5-flash", error="HTTP 401 Unauthorized")

    monkeypatch.setattr(orchestrator.providers["gemini"], "generate", fake_fail)
    res, task_type, fallback_note = orchestrator.generate_reply(
        messages=[{"role": "user", "content": "Summarize my projects"}],
        memories=[],
        docs=[],
    )
    assert res.ok is True
    assert res.is_offline_core is True
    assert "Fallback notice" in res.text
    assert "gemini" in fallback_note.lower()
    assert task_type == "document_analysis"
