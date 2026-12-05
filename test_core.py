import json

import pytest

from pulse.analysis import (
    aggregate,
    check_state_report,
    check_summary,
    check_websites,
    run_offline,
)
from pulse.config import load_settings
from pulse.contracts import PERSPECTIVES, STATES, Evidence, Sentiment
from pulse.diagnostics import classify, redact
from pulse.errors import ConfigError
from pulse.exports import verify_bundle, write_bundle
from pulse.planner import assumptions_for, checklist
from pulse.registry import load_registry


@pytest.fixture()
def registry():
    return load_registry()


def test_offline_covers_15_distinct_assessments(registry):
    snap, recs = registry
    report = run_offline(STATES, snap, recs)
    pairs = {(a.state, a.perspective) for a in report.assessments}
    assert len(report.assessments) == 15 and len(pairs) == 15


def test_classifications(registry):
    snap, recs = registry
    report = run_offline(STATES, snap, recs)
    got = {(a.state, a.perspective): a.classification for a in report.assessments}
    assert got[("Telangana", "harvesting")] == Sentiment.NEGATIVE
    assert got[("Telangana", "business")] == Sentiment.POSITIVE
    assert got[("Kerala", "business")] == Sentiment.MIXED
    assert got[("Karnataka", "harvesting")] == Sentiment.MIXED
    assert got[("Karnataka", "cultural")] == Sentiment.INSUFFICIENT
    # Tamil Nadu has only historical records: context, never a classification
    assert all(got[("Tamil Nadu", p)] == Sentiment.INSUFFICIENT for p in PERSPECTIVES)


def test_historical_records_are_context_only(registry):
    snap, recs = registry
    tn = run_offline(["Tamil Nadu"], snap, recs).states[0]
    assert "historical record" in tn.assessments[2].rationale


def test_regions_websites_and_summary_present(registry):
    snap, recs = registry
    report = run_offline(STATES, snap, recs)
    assert all(len(s.business_regions) >= 5 for s in report.states)
    assert all(len(s.websites) >= 3 for s in report.states)
    assert all(w.url.startswith("https://") for s in report.states for w in s.websites)
    assert report.summary is not None
    assert report.summary.harvesting_sentiment == Sentiment.MIXED
    assert any("Insufficient" in f for f in report.summary.key_findings)


def test_summary_check_catches_unsupported_sentiment(registry):
    snap, recs = registry
    report = run_offline(["Tamil Nadu"], snap, recs)
    bad = report.summary.model_copy(update={"overall_sentiment": Sentiment.POSITIVE,
                                            "business_sentiment": Sentiment.POSITIVE})
    assert check_summary(bad, report.states)
    assert check_summary(report.summary, report.states) == []


def test_aggregate_rules():
    assert aggregate([Sentiment.INSUFFICIENT]) == Sentiment.INSUFFICIENT
    assert aggregate([Sentiment.POSITIVE, Sentiment.NEGATIVE]) == Sentiment.MIXED
    assert aggregate([Sentiment.POSITIVE, Sentiment.NEUTRAL]) == Sentiment.POSITIVE
    assert aggregate([Sentiment.NEUTRAL, Sentiment.INSUFFICIENT]) == Sentiment.NEUTRAL


def test_website_check_rejects_http_and_duplicates(registry):
    snap, recs = registry
    st_ = run_offline(["Kerala"], snap, recs).states[0]
    st_.websites[0].url = "http://insecure.example"
    st_.websites.append(st_.websites[1])
    problems = check_websites(st_)
    assert len(problems) == 2


def test_reference_load_errors(tmp_path):
    from pulse.reference import load_reference
    with pytest.raises(ConfigError):
        load_reference(tmp_path / "nope.json", tmp_path / "nope2.json")


def test_checks_reject_bad_reference(registry):
    snap, recs = registry
    report = run_offline(["Telangana"], snap, recs).states[0]
    report.assessments[2].references = ["NOPE-1"]
    assert any("unknown reference" in p for p in check_state_report(report, "Telangana", recs))


def test_checks_reject_classification_without_evidence(registry):
    snap, recs = registry
    report = run_offline(["Karnataka"], snap, recs).states[0]
    report.assessments[0].classification = Sentiment.POSITIVE
    assert check_state_report(report, "Karnataka", recs)


def test_bundle_roundtrip_and_tamper_detection(registry, tmp_path):
    snap, recs = registry
    write_bundle(run_offline(STATES, snap, recs), tmp_path)
    assert verify_bundle(tmp_path) == []
    (tmp_path / "report.json").write_text("{}", encoding="utf-8")
    assert any("checksum" in p for p in verify_bundle(tmp_path))


def test_verify_missing_manifest(tmp_path):
    assert verify_bundle(tmp_path)


def test_packaged_example_verifies():
    from pulse.config import SEASON_EXAMPLE
    assert verify_bundle(SEASON_EXAMPLE) == []


def test_evidence_rejects_unknown_state():
    with pytest.raises(ValueError):
        Evidence(id="x", state="Goa", perspective="business", topic="t",
                 period="current", signal="positive", summary="s")


def test_duplicate_ids_rejected(tmp_path):
    rec = {"id": "A", "state": "Kerala", "perspective": "business", "topic": "t",
           "period": "current", "signal": "positive", "summary": "s"}
    path = tmp_path / "r.json"
    path.write_text(json.dumps({"snapshot_date": "2026-12-04", "records": [rec, rec]}))
    with pytest.raises(ConfigError):
        load_registry(path)


def test_missing_key_raises(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr("pulse.config.load_dotenv", lambda: None)
    with pytest.raises(ConfigError):
        load_settings()


def test_google_key_takes_precedence(monkeypatch):
    monkeypatch.setattr("pulse.config.load_dotenv", lambda: None)
    monkeypatch.setenv("GOOGLE_API_KEY", "google-one")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-two")
    s = load_settings()
    assert s.api_key == "google-one" and "google-one" not in repr(s)


def test_diagnostics_redact_and_classify():
    assert "AIzaSyABCDEFGHIJKLMNOP" not in redact("bad key AIzaSyABCDEFGHIJKLMNOP here")
    err = classify(RuntimeError("429 RESOURCE_EXHAUSTED daily quota key=AIzaSyABCDEFGHIJ"))
    assert err.category == "quota" and "AIza" not in str(err)
    assert classify(RuntimeError("403 PERMISSION_DENIED")).category == "auth"
    assert classify(RuntimeError("socket timeout")).category == "network"


def test_planner():
    p = "harvesting"
    first = assumptions_for(p)[0]
    assert checklist(p, first)
    with pytest.raises(ValueError):
        checklist(p, "nope")
