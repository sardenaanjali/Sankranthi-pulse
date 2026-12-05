"""Optional research step: Gemini + Google Search grounding proposes CANDIDATE evidence.

Safety design: candidates are never written into the registry automatically. A candidate is
kept only if its publisher matches a source that Google Search actually returned (grounding
metadata), its URL is taken from that metadata (never from the model's text), and it is saved
as verified=false for a human to review before it is copied into data/evidence_registry.json.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import ValidationError

from .config import Settings
from .contracts import PERSPECTIVES, Evidence
from .diagnostics import classify
from .errors import ProviderError

ABBR = {"Andhra Pradesh": "AP", "Telangana": "TG", "Tamil Nadu": "TN",
        "Kerala": "KL", "Karnataka": "KA"}

SYSTEM = (
    "You are a research assistant. Use Google Search to find recent, dated news or official "
    "notices about Sankranthi/Pongal 2027 for ONE state. Return ONLY a JSON array (max 8 items) "
    "of objects with keys: perspective (cultural|business|harvesting), topic, publisher, title, "
    "published (ISO date or month; empty if unknown), period (historical|current|upcoming), "
    "signal (positive|negative|mixed|neutral), summary (one paraphrased sentence). "
    "Only report what a page you found actually says. Never invent publishers, dates or numbers."
)


def build_research_llm(settings: Settings, llm: Any | None = None) -> Any:
    from .provider import build_llm

    llm = llm or build_llm(settings)
    return llm.bind_tools([{"google_search": {}}])


def content_to_text(content: Any) -> str:
    """Gemini may return a str or a list of content blocks; normalise to str."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            b if isinstance(b, str) else str(b.get("text", ""))
            for b in content if isinstance(b, (str, dict))
        )
    return str(content)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def grounded_sources(message: Any) -> list[dict[str, str]]:
    """Extract {uri, title} pairs from the grounding metadata of a LangChain message."""
    meta = getattr(message, "response_metadata", None) or {}
    chunks = (meta.get("grounding_metadata") or {}).get("grounding_chunks") or []
    sources = []
    for chunk in chunks:
        web = chunk.get("web") if isinstance(chunk, dict) else None
        if web and web.get("uri"):
            sources.append({"uri": str(web["uri"]), "title": str(web.get("title", ""))})
    return sources


def _match(publisher: str, sources: list[dict[str, str]]) -> dict[str, str] | None:
    pub = _norm(publisher)
    if not pub:
        return None
    for src in sources:
        title = src["title"]
        root = _norm(title.split(".")[0]) if "." in title else _norm(title)
        if root and (root in pub or pub in _norm(title)):
            return src
    return None


def _json_array(text: str) -> list[dict[str, Any]]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    start, end = cleaned.find("["), cleaned.rfind("]")
    if start == -1 or end <= start:
        raise ProviderError("format", "[format] research output contained no JSON array")
    try:
        data = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError as exc:
        raise ProviderError("format", f"[format] invalid JSON: {exc}") from exc
    return [d for d in data if isinstance(d, dict)]


def research_state(llm: Any, state: str) -> tuple[list[Evidence], int]:
    """Return (kept candidates, number dropped)."""
    try:
        message = llm.invoke([SystemMessage(content=SYSTEM),
                              HumanMessage(content=f"State: {state}")])
    except Exception as exc:  # noqa: BLE001
        raise classify(exc) from None
    items = _json_array(content_to_text(message.content))
    sources = grounded_sources(message)
    kept: list[Evidence] = []
    dropped = 0
    for item in items:
        src = _match(str(item.get("publisher", "")), sources)
        if src is None or item.get("perspective") not in PERSPECTIVES:
            dropped += 1
            continue
        try:
            kept.append(Evidence(
                id=f"{ABBR[state]}-{str(item['perspective'])[0].upper()}-R{len(kept) + 1:02d}",
                state=state, perspective=item["perspective"],
                topic=str(item.get("topic", "")), publisher=str(item.get("publisher", "")),
                title=str(item.get("title", "")), url=src["uri"],
                published=str(item.get("published", "")), period=item.get("period", "current"),
                signal=item.get("signal", "neutral"), summary=str(item.get("summary", "")),
                verified=False,
            ))
        except (ValidationError, KeyError, ValueError):
            dropped += 1
    return kept, dropped


def run_research(states: list[str], snapshot: str, model: str, llm: Any) -> dict[str, Any]:
    records: list[Evidence] = []
    dropped = 0
    for state in states:
        kept, drop = research_state(llm, state)
        records += kept
        dropped += drop
    return {
        "snapshot_date": snapshot,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model": model,
        "note": ("CANDIDATES - review each record and open its URL before copying it into "
                 "data/evidence_registry.json. URLs come from Google Search grounding metadata "
                 "and may be redirect links."),
        "dropped_unmatched": dropped,
        "records": [r.model_dump(mode="json") for r in records],
    }
