"""Common provider adapter interface and response types."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ProviderResult:
    ok: bool
    provider: str
    model: str
    text: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: int = 0
    error: str = ""
    is_offline_core: bool = False
    meta: dict = field(default_factory=dict)


class BaseProvider:
    id: str = "base"
    display_name: str = "Base"
    available_models: list[str] = []
    pricing_note: str = ""

    def is_configured(self) -> bool:
        return False

    def default_model(self) -> str:
        return self.available_models[0] if self.available_models else ""

    def test_connection(self, model: str | None = None) -> ProviderResult:
        raise NotImplementedError

    def generate(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        model: str | None = None,
        temperature: float = 0.5,
    ) -> ProviderResult:
        raise NotImplementedError
