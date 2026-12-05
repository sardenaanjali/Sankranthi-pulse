"""Safe provider diagnostics: classify failures and never leak credentials."""
from __future__ import annotations

import re

from pydantic import ValidationError

from .errors import ProviderError

_SECRET = re.compile(r"(AIza[0-9A-Za-z_\-]{10,}|AQ\.[0-9A-Za-z_\-]{10,}|key=[^&\s]+)")


def redact(text: str) -> str:
    return _SECRET.sub("[REDACTED]", text)


def classify(exc: Exception) -> ProviderError:
    if isinstance(exc, ProviderError):
        return exc
    raw = f"{type(exc).__name__}: {exc}"
    low = raw.lower()
    if isinstance(exc, ValidationError):
        category = "format"
    elif any(k in low for k in ("429", "quota", "resource_exhausted", "rate limit")):
        category = "quota"
    elif any(k in low for k in ("401", "403", "api key", "permission_denied", "unauthenticated")):
        category = "auth"
    elif any(k in low for k in ("404", "not found", "model")):
        category = "model"
    elif any(k in low for k in ("timeout", "connect", "unavailable", "503")):
        category = "network"
    elif any(k in low for k in ("safety", "blocked")):
        category = "safety"
    else:
        category = "other"
    return ProviderError(category, f"[{category}] {redact(raw)[:300]}")
