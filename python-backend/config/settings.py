"""Zero-dependency environment configuration loader for PROJECT ULTRON."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(env_path: Path) -> None:
    """Parse simple KEY=VALUE lines from .env without overriding real env vars."""
    if not env_path.is_file():
        return
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
                value = value[1:-1]
            if key and key not in os.environ:
                os.environ[key] = value
    except OSError:
        pass


_load_dotenv(BASE_DIR / ".env")


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int, minimum: int = 1, maximum: int = 1_000_000) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


def _load_or_create_secret() -> str:
    env_secret = os.getenv("ULTRON_SECRET_KEY", "").strip()
    if len(env_secret) >= 24:
        return env_secret
    secret_file = BASE_DIR / "config" / ".session_secret"
    secret_file.parent.mkdir(parents=True, exist_ok=True)
    if secret_file.is_file():
        existing = secret_file.read_text(encoding="utf-8").strip()
        if len(existing) >= 32:
            return existing
    generated = secrets.token_urlsafe(48)
    try:
        secret_file.write_text(generated, encoding="utf-8")
        os.chmod(secret_file, 0o600)
    except OSError:
        pass
    return generated


def _resolve_sqlite_path(database_url: str) -> Path:
    if database_url.startswith("sqlite:///"):
        raw = database_url[len("sqlite:///"):]
        path = Path(raw)
        if not path.is_absolute():
            path = (BASE_DIR / path).resolve()
        return path
    return (BASE_DIR / "database" / "ultron.db").resolve()


@dataclass
class Settings:
    app_name: str = "ULTRON"
    app_version: str = "1.0.0-phase1"
    host: str = field(default_factory=lambda: os.getenv("ULTRON_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: _env_int("ULTRON_PORT", 8000, 1, 65535))
    env: str = field(default_factory=lambda: os.getenv("ULTRON_ENV", "development").lower())
    log_level: str = field(default_factory=lambda: os.getenv("ULTRON_LOG_LEVEL", "INFO").upper())

    low_perf_default: bool = field(default_factory=lambda: _env_bool("ULTRON_LOW_PERF_DEFAULT", True))
    max_upload_mb: int = field(default_factory=lambda: _env_int("ULTRON_MAX_UPLOAD_MB", 5, 1, 25))
    max_context_memories: int = field(default_factory=lambda: _env_int("ULTRON_MAX_CONTEXT_MEMORIES", 6, 1, 20))
    max_history_messages: int = field(default_factory=lambda: _env_int("ULTRON_MAX_HISTORY_MESSAGES", 16, 2, 40))

    auth_required: bool = field(default_factory=lambda: _env_bool("ULTRON_AUTH_REQUIRED", False))
    secret_key: str = field(default_factory=_load_or_create_secret)
    session_ttl_hours: int = field(default_factory=lambda: _env_int("ULTRON_SESSION_TTL_HOURS", 168, 1, 24 * 30))
    rate_limit_per_min: int = field(default_factory=lambda: _env_int("ULTRON_RATE_LIMIT_PER_MIN", 90, 10, 600))
    cors_origins: list[str] = field(
        default_factory=lambda: [
            item.strip()
            for item in os.getenv(
                "ULTRON_CORS_ORIGINS",
                "http://localhost:8000,http://127.0.0.1:8000",
            ).split(",")
            if item.strip()
        ]
    )

    database_url: str = field(default_factory=lambda: os.getenv("ULTRON_DATABASE_URL", "sqlite:///./database/ultron.db"))
    documents_dir: Path = field(default_factory=lambda: (BASE_DIR / "documents").resolve())
    frontend_dir: Path = field(default_factory=lambda: (BASE_DIR / "frontend").resolve())

    # Server-side AI keys (NEVER serialized to API responses or frontend!)
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip() or os.getenv("GOOGLE_API_KEY", "").strip())
    gemini_default_model: str = field(default_factory=lambda: os.getenv("GEMINI_DEFAULT_MODEL", "gemini-2.5-flash").strip())

    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", "").strip())
    openai_default_model: str = field(default_factory=lambda: os.getenv("OPENAI_DEFAULT_MODEL", "gpt-4o-mini").strip())

    anthropic_api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", "").strip())
    anthropic_default_model: str = field(default_factory=lambda: os.getenv("ANTHROPIC_DEFAULT_MODEL", "claude-3-5-sonnet-latest").strip())

    default_provider: str = field(default_factory=lambda: os.getenv("ULTRON_DEFAULT_PROVIDER", "auto").strip().lower())
    fallback_provider: str = field(default_factory=lambda: os.getenv("ULTRON_FALLBACK_PROVIDER", "local_core").strip().lower())

    weather_city: str = field(default_factory=lambda: os.getenv("ULTRON_WEATHER_CITY", "YourCity").strip())
    openweather_api_key: str = field(default_factory=lambda: os.getenv("ULTRON_OPENWEATHER_API_KEY", "").strip())

    @property
    def sqlite_path(self) -> Path:
        return _resolve_sqlite_path(self.database_url)

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    def provider_configured(self, provider: str) -> bool:
        if provider == "local_core":
            return True
        if provider == "gemini":
            return bool(self.gemini_api_key)
        if provider == "openai":
            return bool(self.openai_api_key)
        if provider == "anthropic":
            return bool(self.anthropic_api_key)
        return False


settings = Settings()
