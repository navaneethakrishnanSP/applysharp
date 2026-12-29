"""Runtime settings, read once from the environment."""

import os
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    gemini_models: tuple[str, ...]
    gemini_base_url: str
    gemini_timeout: int
    gemini_hedge: int
    app_password: str
    tavily_api_key: str
    allowed_origins: tuple[str, ...]
    trusted_proxy_hops: int
    analyses_per_hour: int
    analyses_per_day: int
    max_file_mb: int
    session_ttl: int
    static_dir: str


def _int(env: Mapping[str, str], name: str, default: int) -> int:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    if not raw.isdigit():
        raise ValueError(f"{name} must be a non-negative integer, got {raw!r}")
    return int(raw)


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    env = os.environ if env is None else env
    key = env.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise ValueError("GEMINI_API_KEY is not set. See backend/.env.example.")
    model = env.get("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
    # Tried in order when the main model is slow, overloaded, over quota or retired
    fallbacks = env.get("GEMINI_FALLBACK_MODELS", "gemini-3.6-flash,gemini-3.5-flash-lite").split(",")
    origins = env.get("ALLOWED_ORIGINS", "http://localhost:3000")
    return Settings(
        gemini_api_key=key,
        gemini_models=tuple(dict.fromkeys([model, *(f.strip() for f in fallbacks if f.strip())])),
        gemini_base_url=(
            env.get("GEMINI_BASE_URL", "").strip() or "https://generativelanguage.googleapis.com/v1beta"
        ).rstrip("/"),
        gemini_timeout=_int(env, "GEMINI_TIMEOUT_SECONDS", 75),
        gemini_hedge=_int(env, "GEMINI_HEDGE_SECONDS", 25),
        app_password=env.get("APP_PASSWORD", "").strip(),
        tavily_api_key=env.get("TAVILY_API_KEY", "").strip(),
        allowed_origins=tuple(o.strip().rstrip("/") for o in origins.split(",") if o.strip()),
        trusted_proxy_hops=_int(env, "TRUSTED_PROXY_HOPS", 0),
        analyses_per_hour=_int(env, "ANALYSES_PER_HOUR", 3),
        analyses_per_day=_int(env, "ANALYSES_PER_DAY", 8),
        max_file_mb=_int(env, "MAX_FILE_MB", 5),
        session_ttl=_int(env, "SESSION_TTL_MINUTES", 60) * 60,
        static_dir=env.get("STATIC_DIR", "").strip(),
    )
