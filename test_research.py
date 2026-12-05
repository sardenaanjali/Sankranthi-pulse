import json

import pytest
from langchain_core.messages import AIMessage

from pulse.errors import ProviderError
from pulse.research import grounded_sources, research_state, run_research

GOOD = {"perspective": "harvesting", "topic": "Paddy", "publisher": "Telangana Today",
        "title": "t", "published": "2026-11-12", "period": "current", "signal": "negative",
        "summary": "Farmers reported delays."}


class FakeLLM:
    def __init__(self, items, chunks, content=None):
        meta = {"grounding_metadata": {"grounding_chunks": chunks}}
        self.msg = AIMessage(content=content or json.dumps(items), response_metadata=meta)

    def invoke(self, _messages):
        return self.msg


CHUNKS = [{"web": {"uri": "https://vertex.example/redirect/1", "title": "telanganatoday.com"}}]


def test_candidates_need_a_grounded_source():
    invented = dict(GOOD, publisher="Totally Made Up Gazette")
    kept, dropped = research_state(FakeLLM([GOOD, invented], CHUNKS), "Telangana")
    assert len(kept) == 1 and dropped == 1
    rec = kept[0]
    assert rec.url == "https://vertex.example/redirect/1" and rec.verified is False
    assert rec.id.startswith("TG-H-R")


def test_model_supplied_url_is_ignored():
    item = dict(GOOD, url="https://evil.example/fake")
    kept, _ = research_state(FakeLLM([item], CHUNKS), "Telangana")
    assert "evil" not in kept[0].url


def test_invalid_items_dropped_and_bad_output_raises():
    kept, dropped = research_state(FakeLLM([dict(GOOD, perspective="sports")], CHUNKS), "Kerala")
    assert kept == [] and dropped == 1
    with pytest.raises(ProviderError):
        research_state(FakeLLM([], CHUNKS, content="no json here"), "Kerala")


def test_missing_grounding_metadata_drops_everything():
    kept, dropped = research_state(FakeLLM([GOOD], []), "Telangana")
    assert kept == [] and dropped == 1
    assert grounded_sources(AIMessage(content="x")) == []


def test_run_research_wraps_candidates():
    out = run_research(["Telangana"], "2026-12-04", "m", FakeLLM([GOOD], CHUNKS))
    assert out["records"][0]["verified"] is False and "CANDIDATES" in out["note"]


def test_llm_failure_is_classified():
    class Boom:
        def invoke(self, _):
            raise RuntimeError("429 quota")

    with pytest.raises(ProviderError) as err:
        research_state(Boom(), "Kerala")
    assert err.value.category == "quota"
