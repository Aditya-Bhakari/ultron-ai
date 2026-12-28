"""OpenAI Chat Completions REST adapter (stdlib urllib)."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from ai.providers.base import BaseProvider, ProviderResult
from config.settings import settings


class OpenAIProvider(BaseProvider):
    id = "openai"
    display_name = "OpenAI"
    available_models = ["gpt-4o-mini", "gpt-4o", "o3-mini"]
    pricing_note = "Paid API — requires OpenAI billing credits."

    def is_configured(self) -> bool:
        return bool(settings.openai_api_key)

    def default_model(self) -> str:
        return settings.openai_default_model or self.available_models[0]

    def _call(self, payload: dict, timeout: int = 35) -> tuple[dict | None, str, int]:
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {settings.openai_api_key}",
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
            return None, f"OpenAI HTTP {exc.code}: {detail}", int((time.perf_counter() - started) * 1000)
        except Exception as exc:
            return None, f"OpenAI connection error: {exc}", int((time.perf_counter() - started) * 1000)

    def test_connection(self, model: str | None = None) -> ProviderResult:
        target = model or self.default_model()
        if not self.is_configured():
            return ProviderResult(
                ok=False,
                provider=self.id,
                model=target,
                error="OPENAI_API_KEY is not set in backend .env.",
            )
        body, err, latency = self._call(
            {"model": target, "messages": [{"role": "user", "content": "Reply OK"}], "max_tokens": 5},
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
                error="OPENAI_API_KEY is not set in backend .env.",
            )
        full_messages = [{"role": "system", "content": system_prompt}] + messages
        payload = {"model": target, "messages": full_messages, "temperature": temperature, "max_tokens": 1400}
        body, err, latency = self._call(payload)
        if err or not body:
            return ProviderResult(ok=False, provider=self.id, model=target, latency_ms=latency, error=err)
        try:
            text = body["choices"][0]["message"]["content"].strip()
        except Exception as exc:
            return ProviderResult(
                ok=False,
                provider=self.id,
                model=target,
                latency_ms=latency,
                error=f"Unexpected OpenAI response format: {exc}",
            )
        usage = body.get("usage") or {}
        return ProviderResult(
            ok=True,
            provider=self.id,
            model=target,
            text=text,
            prompt_tokens=int(usage.get("prompt_tokens", 0) or 0),
            completion_tokens=int(usage.get("completion_tokens", 0) or 0),
            latency_ms=latency,
        )
