"""Curated reference data: business regions and websites per state."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import ValidationError

from .config import REGIONS_PATH, WEBSITES_PATH
from .contracts import Website
from .errors import ConfigError


@dataclass
class Reference:
    regions: dict[str, list[str]] = field(default_factory=dict)
    websites: list[Website] = field(default_factory=list)

    def regions_for(self, state: str) -> list[str]:
        return list(self.regions.get(state, []))

    def websites_for(self, state: str) -> list[Website]:
        return [w for w in self.websites if w.state in (state, "South India")]


def load_reference(regions_path: Path = REGIONS_PATH, websites_path: Path = WEBSITES_PATH) -> Reference:
    try:
        regions = json.loads(regions_path.read_text(encoding="utf-8"))
        websites = [Website.model_validate(w)
                    for w in json.loads(websites_path.read_text(encoding="utf-8"))]
    except (OSError, ValueError, ValidationError) as exc:
        raise ConfigError(f"Cannot load reference data: {exc}") from exc
    return Reference(regions=regions, websites=websites)
