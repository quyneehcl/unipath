"""UniPath Vietnam — Read-only Streamlit Frontend (Step 8, V5)."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone

import streamlit as st

# Development: `UNIPATH_DEV=1 streamlit run app/webapp.py` re-imports every app module on each
# rerun, so edits to charts.py, tab1.py, ... show up without restarting the server.
if os.environ.get("UNIPATH_DEV") == "1":
    # Drop the `app` package too: `from app import tab2` would otherwise return the module
    # still attached to the cached package object.
    for _name in [n for n in sys.modules if n == "app" or n.startswith("app.") or n in {
            "data_loader", "overview", "tab1", "tab1_logic", "tab2", "tab2_logic", "charts",
            "row_warnings", "ui_constants", "about_content"}]:
        del sys.modules[_name]

try:
    from app import data_loader
    from app import overview
    from app import tab1
    from app import tab2
    from app.ui_constants import DISCLAIMER_TEXT, GLOBAL_CSS
except ModuleNotFoundError:  # streamlit run app/webapp.py adds app/ to sys.path
    import data_loader  # type: ignore[no-redef]
    import overview  # type: ignore[no-redef]
    import tab1  # type: ignore[no-redef]
    import tab2  # type: ignore[no-redef]
    from ui_constants import DISCLAIMER_TEXT, GLOBAL_CSS  # type: ignore[no-redef]


def _format_exported_at(value: str) -> str:
    try:
        timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return value

    if timestamp.tzinfo is None:
        return timestamp.strftime("%b %d, %Y %H:%M")
    return timestamp.astimezone(timezone.utc).strftime("%b %d, %Y %H:%M UTC")


def main() -> None:
    st.set_page_config(
        page_title="UniPath Vietnam — Cutoff Backtest (2023–2026)",
        page_icon=":material/school:",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)

    # Load read-only bundles from data/app/
    with st.spinner("Loading backtest data..."):
        forecasts_res = data_loader.load_forecasts()
        cutoffs_res = data_loader.load_cutoffs()
        percentile_res = data_loader.load_percentile_tables()
        results_res = data_loader.load_results()
        rq2_bundle = data_loader.load_rq2_bundle()
        rq3_bundle = data_loader.load_rq3_bundle()
        meta_res = data_loader.load_metadata()
        stability_res = data_loader.load_rq1_stability()

    bar, switch = st.columns([5, 1.3], vertical_alignment="bottom")
    with bar:
        st.markdown(
            "<div class='up-appbar'><span class='up-name'>UniPath Vietnam</span>"
            "<span class='up-scope'>Backtest of five cutoff-forecasting methods: B1, B2 and PM "
            "on 2023–2026; Ridge and Hybrid on 2024–2026.</span></div>",
            unsafe_allow_html=True,
        )
    with switch:
        st.toggle(
            "Technical details",
            key="view_technical",
            help=(
                "Off: conclusions and charts in plain terms. On: full metric tables, "
                "bootstrap confidence intervals, robustness checks and subgroups."
            ),
        )
    st.caption(DISCLAIMER_TEXT)

    t_overview, t_program, t_results, t_notes = st.tabs(
        ["Overview", "Explore a program", "Results", "Method & notes"]
    )

    with t_overview:
        overview.render_overview(forecasts_res, percentile_res, results_res, rq2_bundle)

    with t_program:
        tab1.render_tab1(forecasts_res, cutoffs_res, percentile_res)

    with t_results:
        tab2.render_results(
            results_res, rq2_bundle, rq3_bundle, stability_res, percentile_res
        )

    with t_notes:
        tab2.render_method_notes(forecasts_res)

    if meta_res.error or not isinstance(meta_res.data, dict):
        st.caption(
            "Metadata unavailable (data/app/metadata.json missing or invalid).")
    else:
        commit = str(meta_res.data.get("commit", "unknown"))
        exported_at = _format_exported_at(
            str(meta_res.data.get("exported_at", "unknown"))
        )
        st.caption(f"Snapshot commit: {commit} | Exported: {exported_at}")


if __name__ == "__main__":
    main()
