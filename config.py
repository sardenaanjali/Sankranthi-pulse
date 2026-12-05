"""Settings come from the environment; secrets are never hardcoded or logged."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

from .errors import ConfigError

ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = ROOT / "data" / "evidence_registry.json"
SEASON_EXAMPLE = ROOT / "examples" / "season"
LIVE_EXAMPLES = ROOT / "examples" / "live"
REGIONS_PATH = ROOT / "data" / "regions.json"
WEBSITES_PATH = ROOT / "data" / "websites.json"
DEFAULT_MODEL = "gemini-3.6-flash"


@dataclass(frozen=True)
class Settings:
    api_key: str = field(repr=False)  # hidden from repr/logs
    model: str = DEFAULT_MODEL
    temperature: float = 0.1
    max_retries: int = 2


def load_settings() -> Settings:
    """Load live-mode settings. GOOGLE_API_KEY takes precedence over GEMINI_API_KEY."""
    load_dotenv()
    api_key = (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key:
        raise ConfigError(
            "No API key found. Set GOOGLE_API_KEY (or GEMINI_API_KEY) in your environment "
            "or in a local .env copied from .env.example."
        )
    try:
        return Settings(
            api_key=api_key,
            model=os.getenv("GEMINI_MODEL") or DEFAULT_MODEL,
            temperature=float(os.getenv("TEMPERATURE", "0.1")),
            max_retries=int(os.getenv("MAX_RETRIES", "2")),
        )
    except ValueError as exc:
        raise ConfigError(f"Invalid numeric setting: {exc}") from exc
