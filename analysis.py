"""Offline (rule-based) and live (Gemini) analysis, plus the shared evidence checks."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .contracts import (
    PERSPECTIVES,
    Assessment,
    Evidence,
    LiveStateOutput,
    Period,
    SeasonReport,
    Sentiment,
    Signal,
    SouthIndiaSummary,
    StateReport,
)
from .errors import ProviderError
from .provider import invoke_state, invoke_summary
from .reference import Reference, load_reference
from .registry import evidence_for

MAX_ATTEMPTS = 2
DEFAULT_TOPICS = {
    "cultural": "Festival celebrations",
    "business": "Retail and transport",
    "harvesting": "Paddy and sugarcane",
}
OUTLOOK_WORDS = {
    Sentiment.POSITIVE: "supportive operating conditions",
    Sentiment.NEGATIVE: "pressure on operations",
    Sentiment.MIXED: "offsetting pressures",
    Sentiment.NEUTRAL: "no clear change",
}
PLAYBOOK = {
    "cultural": (
        ["Align staffing and stock with local celebration dates"],
        ["Crowd and safety pressure around events"],
        ["Confirm event dates with local authorities", "Plan crowd management"],
    ),
    "business": (
        ["Seasonal gift, travel and visitor-service offers"],
        ["Transport congestion and capacity limits"],
        ["Pre-book transport capacity", "Stagger staffing around peak days"],
    ),
    "harvesting": (
        ["Procurement-linked cash-flow planning"],
        ["Procurement delays or price disputes affecting farmer income"],
        ["Track procurement status weekly", "Plan supplier payment buffers"],
    ),
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def classify_signals(records: list[Evidence]) -> Sentiment:
    current = [r for r in records if r.period == Period.CURRENT]
    if not current:
        return Sentiment.INSUFFICIENT
    c = Counter(r.signal for r in current)
    if (c[Signal.POSITIVE] and c[Signal.NEGATIVE]) or c[Signal.MIXED]:
        return Sentiment.MIXED
    if c[Signal.POSITIVE]:
        return Sentiment.POSITIVE
    if c[Signal.NEGATIVE]:
        return Sentiment.NEGATIVE
    return Sentiment.NEUTRAL


def _assess(state: str, perspective: str, records: list[Evidence]) -> Assessment:
    mine = [r for r in records if r.perspective == perspective]
    label = classify_signals(mine)
    topic = mine[0].topic if mine else DEFAULT_TOPICS[perspective]
    history = [r for r in mine if r.period == Period.HISTORICAL]
    if label == Sentiment.INSUFFICIENT:
        note = (f" {len(history)} historical record(s) exist for context only and are not used "
                "to classify the current season." if history else "")
        return Assessment(
            state=state, perspective=perspective, topic=topic, classification=label,
            rationale="No dated current evidence is registered for this state and perspective."
            + note,
            conditional_outlook=(
                "No direction is inferred. If verified current records are added, "
                "re-run this assessment before making planning decisions."
            ),
            limitations=["Absence of evidence is not evidence of absence."],
            preparation=["Collect verified, dated evidence for this cell."],
        )
    current = [r for r in mine if r.period == Period.CURRENT]
    opp, risk, prep = PLAYBOOK[perspective]
    limits = [f"Based on {len(current)} current record(s); not a demand or revenue forecast."]
    if any(not r.verified for r in current):
        limits.append("Includes unverified records; confirm sources before use.")
    scheduled = [r for r in mine if r.period == Period.UPCOMING]
    expected = (" Scheduled (expectation, not observation): "
                + " ".join(r.summary for r in scheduled)) if scheduled else ""
    return Assessment(
        state=state, perspective=perspective, topic=topic, classification=label,
        rationale="Observed: " + " ".join(r.summary for r in current) + expected,
        conditional_outlook=(
            f"If the {topic.lower()} conditions described persist into January 2027, "
            f"plan for {OUTLOOK_WORDS[label]}. This is a conditional outlook, not a forecast."
        ),
        limitations=limits, opportunities=list(opp), risks=list(risk), preparation=list(prep),
        references=[r.id for r in current],
    )


def analyse_state_offline(
    state: str, records: list[Evidence], reference: Reference | None = None
) -> StateReport:
    ref = reference or load_reference()
    mine = evidence_for(records, state)
    return StateReport(
        state=state,
        business_regions=ref.regions_for(state),
        websites=ref.websites_for(state),
        assessments=[_assess(state, p, mine) for p in PERSPECTIVES],
    )


def aggregate(values: list[Sentiment]) -> Sentiment:
    """Combine sentiments, ignoring Insufficient Data."""
    real = [v for v in values if v != Sentiment.INSUFFICIENT]
    if not real:
        return Sentiment.INSUFFICIENT
    pos, neg = Sentiment.POSITIVE in real, Sentiment.NEGATIVE in real
    if Sentiment.MIXED in real or (pos and neg):
        return Sentiment.MIXED
    if pos:
        return Sentiment.POSITIVE
    if neg:
        return Sentiment.NEGATIVE
    return Sentiment.NEUTRAL


def summarise(states: list[StateReport]) -> SouthIndiaSummary:
    """Rule-based South India consolidation built only from the state reports."""
    def cls(state: StateReport, perspective: str) -> Sentiment:
        return next(a.classification for a in state.assessments if a.perspective == perspective)

    per = {p: aggregate([cls(s, p) for s in states]) for p in PERSPECTIVES}
    overall = aggregate([a.classification for s in states for a in s.assessments])

    def lines(perspective: str) -> list[str]:
        return [f"{s.state}: {a.classification.value} - {a.topic}"
                for s in states for a in s.assessments
                if a.perspective == perspective and a.classification != Sentiment.INSUFFICIENT]

    opportunities = sorted({o for s in states for a in s.assessments
                            if a.classification != Sentiment.INSUFFICIENT
                            for o in a.opportunities})
    gaps = [f"{s.state}/{a.perspective}" for s in states for a in s.assessments
            if a.classification == Sentiment.INSUFFICIENT]
    total = sum(len(s.assessments) for s in states)
    covered = f"{total - len(gaps)} of {total} state-perspective cells have current evidence; "
    findings = [covered + f"{len(gaps)} are Insufficient Data."]
    if gaps:
        findings.append("Evidence gaps: " + ", ".join(gaps))
    return SouthIndiaSummary(
        cultural_sentiment=per["cultural"], business_sentiment=per["business"],
        harvesting_sentiment=per["harvesting"], overall_sentiment=overall,
        common_business_trends=lines("business") or ["No state has current business evidence."],
        regional_differences=[
            f"{s.state}: " + ", ".join(f"{p} {cls(s, p).value}" for p in PERSPECTIVES)
            for s in states],
        major_opportunities=opportunities,
        agricultural_trends=lines("harvesting") or ["No state has current harvesting evidence."],
        key_findings=findings,
    )


def check_summary(summary: SouthIndiaSummary, states: list[StateReport]) -> list[str]:
    """Summary sentiments must agree with the state evidence they consolidate."""
    problems: list[str] = []
    by_persp = {
        "cultural": summary.cultural_sentiment,
        "business": summary.business_sentiment,
        "harvesting": summary.harvesting_sentiment,
    }
    for p, value in by_persp.items():
        cells = [a.classification for s in states for a in s.assessments if a.perspective == p]
        has_evidence = any(c != Sentiment.INSUFFICIENT for c in cells)
        if has_evidence and value == Sentiment.INSUFFICIENT:
            problems.append(f"summary {p} is Insufficient Data but states have evidence")
        if not has_evidence and value != Sentiment.INSUFFICIENT:
            problems.append(f"summary {p} claims a sentiment but no state has evidence")
    return problems


def check_websites(report: StateReport) -> list[str]:
    problems: list[str] = []
    seen: set[str] = set()
    for w in report.websites:
        if not w.name.strip() or not w.url.startswith("https://"):
            problems.append(f"{report.state}: website {w.name!r} needs a name and https URL")
        if w.url in seen:
            problems.append(f"{report.state}: duplicate website {w.url}")
        seen.add(w.url)
    return problems


def run_offline(
    states: list[str], snapshot: str, records: list[Evidence], reference: Reference | None = None
) -> SeasonReport:
    ref = reference or load_reference()
    reports = [analyse_state_offline(s, records, ref) for s in states]
    return SeasonReport(
        snapshot_date=snapshot, mode="offline", generated_at=snapshot,
        states=reports, summary=summarise(reports),
        evidence=[r for r in records if r.state in states],
    )


def check_state_report(
    report: StateReport | LiveStateOutput, state: str, records: list[Evidence]
) -> list[str]:
    """Return a list of problems (empty means the report passes every check)."""
    problems: list[str] = []
    by_id = {r.id: r for r in records}
    if report.state != state:
        problems.append(f"report state {report.state!r} != {state!r}")
    seen = [a.perspective for a in report.assessments]
    if sorted(seen) != sorted(PERSPECTIVES):
        problems.append(f"{state}: expected one assessment per perspective, got {seen}")
    for a in report.assessments:
        tag = f"{state}/{a.perspective}"
        if a.state != state:
            problems.append(f"{tag}: assessment state mismatch")
        if not a.rationale.strip() or not a.conditional_outlook.strip():
            problems.append(f"{tag}: rationale and conditional_outlook are required")
        supply = [r for r in records if r.state == state and r.perspective == a.perspective]
        if a.classification == Sentiment.INSUFFICIENT:
            if a.references:
                problems.append(f"{tag}: Insufficient Data must not cite references")
            continue
        if not supply:
            problems.append(f"{tag}: classified without any registered evidence")
        if not a.references:
            problems.append(f"{tag}: classification needs at least one reference")
        for ref in a.references:
            rec = by_id.get(ref)
            if rec is None:
                problems.append(f"{tag}: unknown reference {ref}")
            elif rec.state != state or rec.perspective != a.perspective:
                problems.append(f"{tag}: reference {ref} is out of scope")
    return problems


def evidence_fingerprint(records: list[Evidence]) -> str:
    payload = json.dumps([r.model_dump(mode="json") for r in records], sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def slug(state: str) -> str:
    return state.lower().replace(" ", "-")


def load_checkpoint(path: Path, state: str, model: str, records: list[Evidence]) -> StateReport | None:
    """Return a reusable, fully re-verified state report, or None."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        report = StateReport.model_validate(data["report"])
    except (OSError, ValueError, KeyError, ValidationError):
        return None
    mine = evidence_for(records, state)
    if data.get("model") != model or data.get("evidence_sha256") != evidence_fingerprint(mine):
        return None
    return report if not check_state_report(report, state, records) else None


def save_checkpoint(path: Path, report: StateReport, model: str, records: list[Evidence]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    mine = evidence_for(records, report.state)
    path.write_text(
        json.dumps(
            {"model": model, "evidence_sha256": evidence_fingerprint(mine),
             "report": report.model_dump(mode="json")},
            indent=2,
        ),
        encoding="utf-8",
    )


def run_live(
    states: list[str],
    snapshot: str,
    records: list[Evidence],
    chain: Any,
    summary_chain: Any,
    model: str,
    checkpoint_dir: Path,
    resume_dir: Path | None = None,
    reference: Reference | None = None,
    log: Callable[[str], None] = print,
) -> SeasonReport:
    """Analyse each state with Gemini, then consolidate. A provider failure stops the run
    (no offline substitute); completed states stay checkpointed for --resume."""
    ref = reference or load_reference()
    reports: list[StateReport] = []
    for state in states:
        reused = None
        if resume_dir is not None:
            reused = load_checkpoint(resume_dir / f"{slug(state)}.json", state, model, records)
        if reused is not None:
            log(f"Reusing verified checkpoint for {state}")
            reports.append(reused)
            save_checkpoint(checkpoint_dir / f"{slug(state)}.json", reused, model, records)
            continue
        log(f"Analysing {state} with {model} ...")
        variables = {
            "state": state,
            "snapshot": snapshot,
            "evidence": json.dumps(
                [r.model_dump(mode="json") for r in evidence_for(records, state)], indent=1
            ),
        }
        out = _analyse_with_retries(chain, variables, state, records)
        report = StateReport(
            state=state,
            business_regions=ref.regions_for(state),
            websites=ref.websites_for(state),
            assessments=out.assessments,
        )
        save_checkpoint(checkpoint_dir / f"{slug(state)}.json", report, model, records)
        reports.append(report)
    log("Consolidating South India summary ...")
    summary = _summarise_with_retries(summary_chain, snapshot, reports)
    return SeasonReport(
        snapshot_date=snapshot, mode="live", model=model, generated_at=_utc_now(),
        states=reports, summary=summary, evidence=[r for r in records if r.state in states],
    )


def _analyse_with_retries(
    chain: Any, variables: dict[str, str], state: str, records: list[Evidence]
) -> LiveStateOutput:
    last = "unknown"
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            out = invoke_state(chain, variables)
        except ProviderError as exc:
            if exc.category == "format" and attempt < MAX_ATTEMPTS:
                last = str(exc)
                continue
            raise
        problems = check_state_report(out, state, records)
        if not problems:
            return out
        last = "; ".join(problems)
    raise ProviderError("format", f"[format] {state}: output failed checks: {last[:300]}")


def _summarise_with_retries(
    chain: Any, snapshot: str, reports: list[StateReport]
) -> SouthIndiaSummary:
    payload = json.dumps([r.model_dump(mode="json") for r in reports], ensure_ascii=False)
    last = "unknown"
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            summary = invoke_summary(chain, {"snapshot": snapshot, "states_json": payload})
        except ProviderError as exc:
            if exc.category == "format" and attempt < MAX_ATTEMPTS:
                last = str(exc)
                continue
            raise
        problems = check_summary(summary, reports)
        if not problems:
            return summary
        last = "; ".join(problems)
    raise ProviderError("format", f"[format] summary failed checks: {last[:300]}")
