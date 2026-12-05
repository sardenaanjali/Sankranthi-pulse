"""Typed contracts shared by analysis, provider, exports and the dashboard."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field, model_validator

STATES = ["Andhra Pradesh", "Telangana", "Tamil Nadu", "Kerala", "Karnataka"]
PERSPECTIVES = ["cultural", "business", "harvesting"]


class Sentiment(str, Enum):
    POSITIVE = "Positive"
    NEGATIVE = "Negative"
    NEUTRAL = "Neutral"
    MIXED = "Mixed"
    INSUFFICIENT = "Insufficient Data"


class Period(str, Enum):
    HISTORICAL = "historical"
    CURRENT = "current"
    UPCOMING = "upcoming"


class Signal(str, Enum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    MIXED = "mixed"
    NEUTRAL = "neutral"


class Evidence(BaseModel):
    """One dated observation. It is an observation, never a forecast."""

    id: str
    state: str
    perspective: str
    topic: str
    publisher: str = ""
    title: str = ""
    url: str = ""
    published: str = ""  # ISO date or month, e.g. 2026-11 ; empty if unknown
    period: Period
    signal: Signal
    summary: str
    verified: bool = False

    @model_validator(mode="after")
    def _known_values(self) -> Evidence:
        if self.state not in STATES:
            raise ValueError(f"unknown state: {self.state}")
        if self.perspective not in PERSPECTIVES:
            raise ValueError(f"unknown perspective: {self.perspective}")
        return self


class Assessment(BaseModel):
    state: str
    perspective: str
    topic: str
    classification: Sentiment
    rationale: str
    conditional_outlook: str
    limitations: list[str] = Field(default_factory=list)
    opportunities: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    preparation: list[str] = Field(default_factory=list)
    references: list[str] = Field(default_factory=list)  # evidence ids


class Website(BaseModel):
    name: str
    url: str
    information_available: str = ""
    state: str = ""  # a state name or "South India"
    reason_for_selection: str = ""
    status: str = ""  # how the site was checked


class LiveStateOutput(BaseModel):
    """What the model is asked to return: assessments only. Regions and websites come
    from curated reference data so the model cannot invent them."""

    state: str
    assessments: list[Assessment]


class StateReport(BaseModel):
    state: str
    business_regions: list[str] = Field(default_factory=list)
    websites: list[Website] = Field(default_factory=list)
    assessments: list[Assessment]


class SouthIndiaSummary(BaseModel):
    cultural_sentiment: Sentiment
    business_sentiment: Sentiment
    harvesting_sentiment: Sentiment
    overall_sentiment: Sentiment
    common_business_trends: list[str] = Field(default_factory=list)
    regional_differences: list[str] = Field(default_factory=list)
    major_opportunities: list[str] = Field(default_factory=list)
    agricultural_trends: list[str] = Field(default_factory=list)
    key_findings: list[str] = Field(default_factory=list)


class SeasonReport(BaseModel):
    project: str = "Sankranthi Pulse"
    festival: str = "Sankranthi / Pongal 2027"
    snapshot_date: str
    mode: str  # "offline" or "live"
    model: str | None = None
    generated_at: str
    states: list[StateReport]
    summary: SouthIndiaSummary | None = None
    evidence: list[Evidence] = Field(default_factory=list)

    @property
    def assessments(self) -> list[Assessment]:
        return [a for s in self.states for a in s.assessments]
