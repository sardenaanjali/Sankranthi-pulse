"""Bundle export (JSON + CSV + manifest) and verification."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

from pydantic import ValidationError

from .analysis import check_state_report, check_summary, check_websites
from .contracts import PERSPECTIVES, SeasonReport

CSV_FIELDS = [
    "state", "perspective", "topic", "classification", "rationale", "conditional_outlook",
    "limitations", "opportunities", "risks", "preparation", "references",
]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_bundle(report: SeasonReport, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    report_path = directory / "report.json"
    csv_path = directory / "assessments.csv"
    report_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for a in report.assessments:
            row = a.model_dump(mode="json")
            writer.writerow({k: " | ".join(v) if isinstance(v, list) else v
                             for k, v in row.items() if k in CSV_FIELDS})
    manifest = {
        "schema": 1,
        "mode": report.mode,
        "model": report.model,
        "snapshot_date": report.snapshot_date,
        "states": [s.state for s in report.states],
        "assessment_count": len(report.assessments),
        "files": {"report.json": _sha256(report_path), "assessments.csv": _sha256(csv_path)},
    }
    (directory / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return directory


def verify_bundle(directory: Path) -> list[str]:
    """Return problems found. Detects inconsistencies, not factual truth or authorship."""
    problems: list[str] = []
    try:
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"cannot read manifest.json: {exc}"]
    for name, expected in manifest.get("files", {}).items():
        path = directory / name
        if not path.exists():
            problems.append(f"missing file: {name}")
        elif _sha256(path) != expected:
            problems.append(f"checksum mismatch: {name}")
    if problems:
        return problems
    try:
        report = SeasonReport.model_validate_json((directory / "report.json").read_text("utf-8"))
    except (OSError, ValidationError) as exc:
        return [f"report.json invalid: {exc}"]
    pairs = [(a.state, a.perspective) for a in report.assessments]
    expected_count = len(report.states) * len(PERSPECTIVES)
    if len(pairs) != expected_count or len(set(pairs)) != expected_count:
        problems.append(f"expected {expected_count} distinct assessments, found {len(set(pairs))}")
    if manifest.get("assessment_count") != len(pairs):
        problems.append("manifest assessment_count does not match report")
    with (directory / "assessments.csv").open(newline="", encoding="utf-8") as fh:
        if sum(1 for _ in csv.DictReader(fh)) != len(pairs):
            problems.append("CSV row count does not match report")
    for s in report.states:
        problems += check_state_report(s, s.state, report.evidence)
        problems += check_websites(s)
    if report.summary is None:
        problems.append("report has no South India summary")
    else:
        problems += check_summary(report.summary, report.states)
    return problems
