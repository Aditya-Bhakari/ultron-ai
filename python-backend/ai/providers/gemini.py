"""Google Gemini REST adapter (stdlib urllib — zero heavy SDK dependencies)."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from ai.providers.base import BaseProvider, ProviderResult
from config.settings import settings


class GeminiProvider(BaseProvider):
    id = "gemini"
    display_name = "Google Gemini"
    available_models = ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"]
    pricing_note = "Free tier available via Google AI Studio (rate-limited). Paid tier optional."

    def is_configured(self) -> bool:
        return bool(settings.gemini_api_key)

    def default_model(self) -> str:
        return settings.gemini_default_model or self.available_models[0]

    def _call(self, payload: dict, model: str, timeout: int = 35) -> tuple[dict | None, str, int]:
        endpoints = [
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            f"https://aiplatform.googleapis.com/v1beta1/publishers/google/models/{model}:generateContent",
        ]
        last_err = "Gemini call failed"
        started = time.perf_counter()
        for url in endpoints:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": settings.gemini_api_key,
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                    return body, "", int((time.perf_counter() - started) * 1000)
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="ignore")[:320]
                last_err = f"Gemini HTTP {exc.code}: {detail}"
                if exc.code not in (401, 403, 404):
                    break
            except Exception as exc:
                last_err = f"Gemini connection error: {exc}"
                break
        return None, last_err, int((time.perf_counter() - started) * 1000)

    def test_connection(self, model: str | None = None) -> ProviderResult:
        target = model or self.default_model()
        if not self.is_configured():
            return ProviderResult(
                ok=False,
                provider=self.id,
                model=target,
                error="GEMINI_API_KEY is not set in backend .env.",
            )
        payload = {
            "contents": [{"role": "user", "parts": [{"text": "Reply strictly with: OK"}]}],
            "generationConfig": {"maxOutputTokens": 8, "temperature": 0},
        }
        body, err, latency = self._call(payload, target, timeout=15)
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
                error="GEMINI_API_KEY is not set in backend .env.",
            )
        contents = []
        for msg in messages:
            role = "model" if msg["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": msg["content"]}]})
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {"temperature": temperature, "maxOutputTokens": 1400},
        }
        body, err, latency = self._call(payload, target)
        if err or not body:
            return ProviderResult(ok=False, provider=self.id, model=target, latency_ms=latency, error=err)
        try:
            candidates = body.get("candidates") or []
            parts = candidates[0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts).strip()
        except Exception as exc:
            return ProviderResult(
                ok=False,
                provider=self.id,
                model=target,
                latency_ms=latency,
                error=f"Unexpected Gemini response format: {exc}",
            )
        usage = body.get("usageMetadata") or {}
        return ProviderResult(
            ok=True,
            provider=self.id,
            model=target,
            text=text,
            prompt_tokens=int(usage.get("promptTokenCount", 0) or 0),
            completion_tokens=int(usage.get("candidatesTokenCount", 0) or 0),
            latency_ms=latency,
        )
