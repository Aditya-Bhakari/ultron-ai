"""Anthropic Claude Messages REST adapter (stdlib urllib)."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from ai.providers.base import BaseProvider, ProviderResult
from config.settings import settings


class AnthropicProvider(BaseProvider):
    id = "anthropic"
    display_name = "Anthropic Claude"
    available_models = ["claude-3-5-sonnet-latest", "claude-3-5-haiku-latest"]
    pricing_note = "Paid API — requires Anthropic API credits."

    def is_configured(self) -> bool:
        return bool(settings.anthropic_api_key)

    def default_model(self) -> str:
        return settings.anthropic_default_model or self.available_models[0]

    def _call(self, payload: dict, timeout: int = 35) -> tuple[dict | None, str, int]:
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-api-key": settings.anthropic_api_key,
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )
        started = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                return body, "", int((time.perf_counter() - started) * 1000)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")[:320]
            return None, f"Anthropic HTTP {exc.code}: {detail}", int((time.perf_counter() - started) * 1000)
        except Exception as exc:
            return None, f"Anthropic connection error: {exc}", int((time.perf_counter() - started) * 1000)

    def test_connection(self, model: str | None = None) -> ProviderResult:
        target = model or self.default_model()
        if not self.is_configured():
            return ProviderResult(
                ok=False,
                provider=self.id,
                model=target,
                error="ANTHROPIC_API_KEY is not set in backend .env.",
            )
        body, err, latency = self._call(
            {"model": target, "max_tokens": 8, "messages": [{"role": "user", "content": "Reply OK"}]},
            timeout=15,
        )
        if err or not body:
            return ProviderResult(ok=False, provider=self.id, model=target, latency_ms=latency, error=err)
        return ProviderResult(ok=True, provider=self.id, model=target, text="OK", latency_ms=latency)

    def generate(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        model: str | None = None,
        temperature: float = 0.5,
    ) -> ProviderResult:
        target = model or self.default_model()
        if not self.is_configured():
            return ProviderResult(
                ok=False,
                provider=self.id,
                model=target,
                error="ANTHROPIC_API_KEY is not set in backend .env.",
            )
        payload = {
            "model": target,
            "system": system_prompt,
            "messages": messages,
            "max_tokens": 1400,
            "temperature": temperature,
        }
        body, err, latency = self._call(payload)
        if err or not body:
            return ProviderResult(ok=False, provider=self.id, model=target, latency_ms=latency, error=err)
        try:
            blocks = body.get("content") or []
            text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
        except Exception as exc:
            return ProviderResult(
                ok=False,
                provider=self.id,
                model=target,
                latency_ms=latency,
                error=f"Unexpected Anthropic response format: {exc}",
            )
        usage = body.get("usage") or {}
        return ProviderResult(
            ok=True,
            provider=self.id,
            model=target,
            text=text,
            prompt_tokens=int(usage.get("input_tokens", 0) or 0),
            completion_tokens=int(usage.get("output_tokens", 0) or 0),
            latency_ms=latency,
        )
