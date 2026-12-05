"""Loads the dated evidence registry."""
from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from .config import REGISTRY_PATH
from .contracts import Evidence
from .errors import ConfigError


def load_registry(path: Path = REGISTRY_PATH) -> tuple[str, list[Evidence]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        records = [Evidence.model_validate(r) for r in data["records"]]
        snapshot = str(data["snapshot_date"])
    except (OSError, json.JSONDecodeError, KeyError, ValidationError) as exc:
        raise ConfigError(f"Cannot load evidence registry {path}: {exc}") from exc
    ids = [r.id for r in records]
    if len(ids) != len(set(ids)):
        raise ConfigError("Evidence registry contains duplicate ids.")
    return snapshot, records


def evidence_for(records: list[Evidence], state: str) -> list[Evidence]:
    return [r for r in records if r.state == state]
