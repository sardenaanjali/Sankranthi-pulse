import pytest

from pulse.analysis import analyse_state_offline, run_live, summarise
from pulse.cli import main
from pulse.contracts import STATES, LiveStateOutput, Sentiment, SouthIndiaSummary
from pulse.errors import ProviderError
from pulse.registry import load_registry


class FakeChain:
    """Returns a deterministic LiveStateOutput built from the supplied evidence."""

    def __init__(self, fail_on=None, bad_ref=False):
        self.calls, self.fail_on, self.bad_ref = [], fail_on, bad_ref

    def invoke(self, variables):
        state = variables["state"]
        self.calls.append(state)
        if state == self.fail_on:
            raise RuntimeError("429 RESOURCE_EXHAUSTED daily quota")
        _, recs = load_registry()
        rep = analyse_state_offline(state, recs)
        if self.bad_ref:
            rep.assessments[0].classification = Sentiment.POSITIVE
            rep.assessments[0].references = ["MADE-UP"]
        return LiveStateOutput(state=state, assessments=rep.assessments)


class FakeSummaryChain:
    def __init__(self, summary=None):
        self.summary, self.calls = summary, 0

    def invoke(self, variables):
        import json

        from pulse.contracts import StateReport
        self.calls += 1
        if self.summary:
            return self.summary
        states = [StateReport.model_validate(s) for s in json.loads(variables["states_json"])]
        return summarise(states)


def _run(states, chain, tmp, **kw):
    snap, recs = load_registry()
    return run_live(states, snap, recs, chain, kw.pop("summary_chain", FakeSummaryChain()),
                    kw.pop("model", "m"), tmp, log=lambda _: None, **kw)


def test_live_run_and_resume(tmp_path):
    chain = FakeChain(fail_on="Tamil Nadu")
    with pytest.raises(ProviderError) as err:
        _run(STATES, chain, tmp_path / "a")
    assert err.value.category == "quota"
    assert {p.stem for p in (tmp_path / "a").glob("*.json")} == {"andhra-pradesh", "telangana"}
    chain2 = FakeChain()
    report = _run(STATES, chain2, tmp_path / "b", resume_dir=tmp_path / "a")
    assert chain2.calls == ["Tamil Nadu", "Kerala", "Karnataka"]  # first two reused
    assert len(report.assessments) == 15 and report.mode == "live"
    assert report.summary is not None and report.states[0].business_regions
    assert report.states[0].websites


def test_resume_ignores_other_model(tmp_path):
    _run(["Kerala"], FakeChain(), tmp_path / "a", model="model-a")
    chain = FakeChain()
    _run(["Kerala"], chain, tmp_path / "b", model="model-b", resume_dir=tmp_path / "a")
    assert chain.calls == ["Kerala"]


def test_invented_reference_is_rejected(tmp_path):
    with pytest.raises(ProviderError) as err:
        _run(["Kerala"], FakeChain(bad_ref=True), tmp_path)
    assert err.value.category == "format"


def test_unsupported_summary_is_rejected(tmp_path):
    bad = SouthIndiaSummary(
        cultural_sentiment=Sentiment.INSUFFICIENT, business_sentiment=Sentiment.INSUFFICIENT,
        harvesting_sentiment=Sentiment.INSUFFICIENT, overall_sentiment=Sentiment.POSITIVE)
    with pytest.raises(ProviderError) as err:
        _run(["Kerala"], FakeChain(), tmp_path, summary_chain=FakeSummaryChain(bad))
    assert err.value.category == "format"


def test_dict_and_none_results_handled():
    from pulse.provider import invoke_state

    class DictChain:
        def invoke(self, _):
            return {"state": "Kerala", "assessments": []}

    assert isinstance(invoke_state(DictChain(), {}), LiveStateOutput)

    class BadChain:
        def invoke(self, _):
            return None

    with pytest.raises(ProviderError):
        invoke_state(BadChain(), {})


def test_cli_offline_and_verify(tmp_path, capsys):
    out = tmp_path / "bundle"
    assert main(["--state", "kerala", "--offline", "--bundle-dir", str(out)]) == 0
    assert main(["--verify", str(out)]) == 0
    assert "OK" in capsys.readouterr().out
    (out / "assessments.csv").write_text("tampered")
    assert main(["--verify", str(out)]) == 1


def test_cli_errors(capsys, monkeypatch):
    assert main(["--state", "Goa", "--offline"]) == 1
    with pytest.raises(SystemExit):
        main(["--offline"])
    monkeypatch.setattr("pulse.config.load_dotenv", lambda: None)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert main(["--all", "--live"]) == 1
    assert "API key" in capsys.readouterr().err
    assert main(["--all", "--research"]) == 1


def test_cli_live_quota_prints_resume_hint(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("pulse.config.load_dotenv", lambda: None)
    monkeypatch.setenv("GOOGLE_API_KEY", "k")
    monkeypatch.setattr("pulse.cli.build_llm", lambda s: object())
    monkeypatch.setattr("pulse.cli.build_chain", lambda s, llm: FakeChain(fail_on="Telangana"))
    monkeypatch.setattr("pulse.cli.build_summary_chain", lambda s, llm: FakeSummaryChain())
    assert main(["--all", "--live", "--bundle-dir", str(tmp_path / "run")]) == 2
    out = capsys.readouterr().out
    assert "Resume with" in out and (tmp_path / "run" / "states" / "andhra-pradesh.json").exists()
