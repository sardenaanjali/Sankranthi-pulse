"""Streamlit dashboard: python -m streamlit run dashboard.py"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from pulse.analysis import run_live, run_offline
from pulse.config import LIVE_EXAMPLES, SEASON_EXAMPLE, load_settings
from pulse.contracts import PERSPECTIVES, STATES, SeasonReport
from pulse.errors import PulseError
from pulse.planner import assumptions_for, checklist
from pulse.provider import build_chain, build_llm, build_summary_chain
from pulse.registry import load_registry

st.set_page_config(page_title="Sankranthi Pulse", layout="wide")


def _load_default() -> SeasonReport:
    path = SEASON_EXAMPLE / "report.json"
    if path.exists():
        return SeasonReport.model_validate_json(path.read_text(encoding="utf-8"))
    snapshot, records = load_registry()
    return run_offline(STATES, snapshot, records)


def _show(report: SeasonReport, perspective: str | None = None, state: str | None = None) -> None:
    for a in report.assessments:
        if (perspective and a.perspective != perspective) or (state and a.state != state):
            continue
        with st.expander(f"{a.state} · {a.perspective} · {a.classification.value}"):
            st.markdown(f"**Topic:** {a.topic}")
            st.markdown(f"**Rationale:** {a.rationale}")
            st.markdown(f"**Conditional outlook:** {a.conditional_outlook}")
            for title, items in [("Limitations", a.limitations), ("Opportunities", a.opportunities),
                                 ("Risks", a.risks), ("Preparation", a.preparation),
                                 ("References", a.references)]:
                if items:
                    st.markdown(f"**{title}:** " + "; ".join(items))


if "report" not in st.session_state:
    st.session_state["report"] = _load_default()
report: SeasonReport = st.session_state["report"]

st.title("Sankranthi Pulse")
st.caption(f"{report.mode} report · snapshot {report.snapshot_date}"
           + (f" · model {report.model}" if report.model else ""))

tabs = st.tabs(["Season overview", "Regional explorer", "Business intelligence",
                "Harvest watch", "Evidence explorer", "Readiness planner", "Analysis studio"])

with tabs[0]:
    st.subheader("Five-state matrix (states are compared, not ranked)")
    matrix = {s.state: {a.perspective: a.classification.value for a in s.assessments}
              for s in report.states}
    st.dataframe(pd.DataFrame(matrix).T[PERSPECTIVES])
    if report.summary is not None:
        sm = report.summary
        st.subheader("South India consolidation")
        c = st.columns(4)
        c[0].metric("Cultural", sm.cultural_sentiment.value)
        c[1].metric("Business", sm.business_sentiment.value)
        c[2].metric("Harvesting", sm.harvesting_sentiment.value)
        c[3].metric("Overall", sm.overall_sentiment.value)
        for title, items in [("Common business trends", sm.common_business_trends),
                             ("Regional differences", sm.regional_differences),
                             ("Major opportunities", sm.major_opportunities),
                             ("Agricultural trends", sm.agricultural_trends),
                             ("Key findings", sm.key_findings)]:
            with st.expander(title):
                for item in items:
                    st.write(f"- {item}")
    st.subheader("Evidence by time perspective")
    if report.evidence:
        counts = pd.DataFrame([e.model_dump(mode="json") for e in report.evidence])
        st.dataframe(pd.crosstab(counts["state"], counts["period"]))
    else:
        st.info("No evidence records in this report.")

with tabs[1]:
    choice = st.selectbox("State", [s.state for s in report.states])
    current = next(s for s in report.states if s.state == choice)
    with st.expander("Business regions"):
        for region in current.business_regions:
            st.write(f"- {region}")
    with st.expander("Websites for festival business and agri markets"):
        for w in current.websites:
            st.markdown(f"**[{w.name}]({w.url})** - {w.information_available}  \n"
                        f"_{w.reason_for_selection}_ ({w.status})")
    _show(report, state=choice)

with tabs[2]:
    _show(report, perspective="business")

with tabs[3]:
    _show(report, perspective="harvesting")

with tabs[4]:
    ev = pd.DataFrame([e.model_dump(mode="json") for e in report.evidence])
    if ev.empty:
        st.info("No evidence records in this report.")
    else:
        for col in ["state", "perspective", "topic", "publisher", "period"]:
            options = sorted(x for x in ev[col].unique() if x)
            picked = st.multiselect(col.title(), options)
            if picked:
                ev = ev[ev[col].isin(picked)]
        c1, c2 = st.columns(2)
        start = c1.text_input("Published from (YYYY-MM or YYYY-MM-DD)")
        end = c2.text_input("Published to (YYYY-MM or YYYY-MM-DD)")
        if start:
            ev = ev[ev["published"] >= start]
        if end:
            ev = ev[(ev["published"] != "") & (ev["published"] <= end + "~")]
        st.dataframe(ev)
        for _, row in ev.iterrows():
            with st.expander(f"{row['id']} · {row['topic']}"):
                st.write(row["summary"])
                st.caption(f"{row['publisher'] or 'publisher unknown'} · "
                           f"{row['published'] or 'date unknown'} · "
                           f"{'verified' if row['verified'] else 'UNVERIFIED'}")
                if row["url"]:
                    st.write(row["url"])

with tabs[5]:
    st.caption("Hypothetical assumptions change the checklist only. No demand or revenue is invented.")
    p = st.selectbox("Perspective", PERSPECTIVES)
    assumption = st.selectbox("Assumption", assumptions_for(p))
    for item in checklist(p, assumption):
        st.checkbox(item, key=f"{p}-{assumption}-{item}")

with tabs[6]:
    saved = sorted(d.name for d in LIVE_EXAMPLES.glob("*") if (d / "report.json").exists())
    if saved:
        pick = st.selectbox("Open a saved live state (no quota used)", saved)
        if st.button("Open saved state"):
            path = LIVE_EXAMPLES / pick / "report.json"
            st.session_state["report"] = SeasonReport.model_validate_json(
                path.read_text(encoding="utf-8"))
            st.rerun()
    mode = st.radio("Run a new analysis", ["offline", "live"], horizontal=True)
    chosen = st.multiselect("States", STATES, default=STATES)
    if st.button("Run analysis") and chosen:
        try:
            snapshot, records = load_registry()
            if mode == "offline":
                st.session_state["report"] = run_offline(chosen, snapshot, records)
            else:
                settings = load_settings()
                llm = build_llm(settings)
                st.session_state["report"] = run_live(
                    chosen, snapshot, records, build_chain(settings, llm),
                    build_summary_chain(settings, llm), settings.model,
                    LIVE_EXAMPLES.parent.parent / "output" / "dashboard-states")
            st.rerun()
        except PulseError as exc:
            st.error(str(exc))
    st.download_button("Download active report (JSON)", report.model_dump_json(indent=2),
                       file_name="sankranthi_report.json", mime="application/json")
