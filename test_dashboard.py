from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest

DASHBOARD = str(Path(__file__).resolve().parent.parent / "dashboard.py")


def test_dashboard_loads_default_report():
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    assert len(at.tabs) == 7


def test_dashboard_switches_between_offline_reports():
    from pulse.analysis import run_offline
    from pulse.registry import load_registry

    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    snap, recs = load_registry()
    at.session_state["report"] = run_offline(["Kerala"], snap, recs)
    at.run()
    assert not at.exception
    at.session_state["report"] = run_offline(["Kerala", "Telangana"], snap, recs)
    at.run()
    assert not at.exception
