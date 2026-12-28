"""Modular AI orchestrator: task routing, fallback handling, and usage logging."""

from __future__ import annotations

import uuid

from ai.local_core import run_local_core
from ai.prompt_builder import build_system_prompt
from ai.providers.anthropic_provider import AnthropicProvider
from ai.providers.base import BaseProvider, ProviderResult
from ai.providers.gemini import GeminiProvider
from ai.providers.openai_provider import OpenAIProvider
from config.settings import settings
from database.db import db, utc_now_iso

# Indicative per-1M-token estimates (USD) — clearly marked as estimates in UI
ESTIMATED_RATES_PER_M: dict[str, tuple[float, float]] = {
    "gemini-2.5-flash": (0.0, 0.0),  # Free tier indicative; paid varies
    "gemini-2.0-flash": (0.0, 0.0),
    "gemini-2.5-pro": (1.25, 10.0),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.0),
    "o3-mini": (1.10, 4.40),
    "claude-3-5-sonnet-latest": (3.00, 15.0),
    "claude-3-5-haiku-latest": (0.80, 4.00),
}


def estimate_cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    rates = ESTIMATED_RATES_PER_M.get(model)
    if not rates:
        return 0.0
    return round((prompt_tokens / 1_000_000) * rates[0] + (completion_tokens / 1_000_000) * rates[1], 6)


def classify_task(text: str) -> str:
    low = (text or "").lower()
    if any(k in low for k in ["image", "screenshot", "diagram", "photo", "circuit photo"]):
        return "vision"
    if any(k in low for k in ["document", "pdf", "docx", "uploaded file", "summarize"]):
        return "document_analysis"
    if any(k in low for k in ["code", "python", "debug", "error", "function", "loop", "javascript", "html", "css", "arduino", "sql", "bug", "script"]):
        return "coding"
    if any(k in low for k in ["analyze", "architecture", "compare", "tradeoff", "design", "plan", "roadmap", "algorithm"]):
        return "reasoning"
    return "general"


class AIOrchestrator:
    def __init__(self) -> None:
        self.providers: dict[str, BaseProvider] = {
            "gemini": GeminiProvider(),
            "openai": OpenAIProvider(),
            "anthropic": AnthropicProvider(),
        }

    def provider_statuses(self) -> list[dict]:
        selected = str(db.get_setting("selected_provider", settings.default_provider) or "auto")
        fallback = str(db.get_setting("fallback_provider", settings.fallback_provider) or "local_core")
        rows = [
            {
                "id": "local_core",
                "name": "Offline Core (Phase 1)",
                "configured": True,
                "is_cloud_llm": False,
                "default_model": "ultron-local-core-v1",
                "models": ["ultron-local-core-v1"],
                "pricing_note": "Free & offline. Deterministic database engine — NOT a cloud LLM.",
                "is_selected": selected == "local_core",
                "is_fallback": fallback == "local_core",
                "env_var": None,
            }
        ]
        env_map = {
            "gemini": "GEMINI_API_KEY",
            "openai": "OPENAI_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
        }
        for pid, provider in self.providers.items():
            rows.append(
                {
                    "id": pid,
                    "name": provider.display_name,
                    "configured": provider.is_configured(),
                    "is_cloud_llm": True,
                    "default_model": provider.default_model(),
                    "models": provider.available_models,
                    "pricing_note": provider.pricing_note,
                    "is_selected": selected == pid,
                    "is_fallback": fallback == pid,
                    "env_var": env_map[pid],
                }
            )
        return rows

    def choose_route(self, task_type: str, override_provider: str | None = None, override_model: str | None = None) -> tuple[str, str]:
        selected = (override_provider or str(db.get_setting("selected_provider", settings.default_provider) or "auto")).lower()
        chosen_model = (override_model or str(db.get_setting("selected_model", "") or "")).strip()

        if selected == "local_core":
            return "local_core", "ultron-local-core-v1"

        if selected in self.providers and self.providers[selected].is_configured():
            model = chosen_model if chosen_model in self.providers[selected].available_models else self.providers[selected].default_model()
            return selected, model

        if selected == "auto":
            # Task-aware routing preference order (only selects configured providers!)
            preference_order = {
                "coding": ["anthropic", "gemini", "openai"],
                "reasoning": ["anthropic", "gemini", "openai"],
                "document_analysis": ["gemini", "anthropic", "openai"],
                "vision": ["gemini", "openai", "anthropic"],
                "general": ["gemini", "openai", "anthropic"],
            }.get(task_type, ["gemini", "openai", "anthropic"])

            for pid in preference_order:
                if self.providers[pid].is_configured():
                    return pid, self.providers[pid].default_model()

        return "local_core", "ultron-local-core-v1"

    def test_provider(self, provider_id: str, model: str | None = None) -> ProviderResult:
        if provider_id == "local_core":
            return ProviderResult(
                ok=True,
                provider="local_core",
                model="ultron-local-core-v1",
                text="Offline Core healthy — SQLite memory reachable.",
                latency_ms=1,
                is_offline_core=True,
            )
        provider = self.providers.get(provider_id)
        if not provider:
            return ProviderResult(ok=False, provider=provider_id, model=model or "", error="Unknown provider.")
        return provider.test_connection(model=model)

    def _log_usage(self, res: ProviderResult, task_type: str) -> None:
        total = res.prompt_tokens + res.completion_tokens
        cost = estimate_cost_usd(res.model, res.prompt_tokens, res.completion_tokens)
        with db.connect() as conn:
            conn.execute(
                """
                INSERT INTO usage_logs
                (id, provider, model, task_type, prompt_tokens, completion_tokens, total_tokens,
                 estimated_cost_usd, latency_ms, status, error_message, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    res.provider,
                    res.model,
                    task_type,
                    res.prompt_tokens,
                    res.completion_tokens,
                    total,
                    cost,
                    res.latency_ms,
                    "ok" if res.ok else "error",
                    res.error[:300],
                    utc_now_iso(),
                ),
            )

    def generate_reply(
        self,
        messages: list[dict[str, str]],
        memories: list[dict],
        docs: list[dict],
        language: str = "en",
        teaching_mode: bool = True,
        override_provider: str | None = None,
        override_model: str | None = None,
    ) -> tuple[ProviderResult, str, str]:
        latest_user = messages[-1]["content"] if messages else ""
        task_type = classify_task(latest_user)
        provider_id, model = self.choose_route(task_type, override_provider, override_model)
        system_prompt = build_system_prompt(
            memories=memories,
            docs=docs,
            language=language,
            teaching_mode=teaching_mode,
            task_type=task_type,
        )

        fallback_note = ""
        if provider_id == "local_core":
            res = run_local_core(latest_user, memories, docs, language=language, teaching_mode=teaching_mode)
            self._log_usage(res, task_type)
            return res, task_type, fallback_note

        primary = self.providers[provider_id]
        res = primary.generate(system_prompt=system_prompt, messages=messages, model=model)
        self._log_usage(res, task_type)
        if res.ok:
            return res, task_type, fallback_note

        # Try configured fallback provider honestly
        fallback_id = str(db.get_setting("fallback_provider", "local_core") or "local_core").lower()
        fallback_note = f"{primary.display_name} failed ({res.error[:140]}); switched to {fallback_id}."
        if fallback_id in self.providers and fallback_id != provider_id and self.providers[fallback_id].is_configured():
            fb = self.providers[fallback_id].generate(system_prompt=system_prompt, messages=messages)
            self._log_usage(fb, task_type)
            if fb.ok:
                return fb, task_type, fallback_note

        local_res = run_local_core(latest_user, memories, docs, language=language, teaching_mode=teaching_mode)
        local_res.text = f"> *Fallback notice:* {fallback_note}\n\n" + local_res.text
        self._log_usage(local_res, task_type)
        return local_res, task_type, fallback_note


orchestrator = AIOrchestrator()
