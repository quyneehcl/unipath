"""UniPath Vietnam — Read-only Streamlit Frontend (Step 8, V5)."""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import streamlit as st

try:
    from app import data_loader
    from app import tab1
    from app import tab2
    from app.ui_constants import DISCLAIMER_TEXT, GLOBAL_CSS
except ModuleNotFoundError:  # streamlit run app/webapp.py adds app/ to sys.path
    import data_loader  # type: ignore[no-redef]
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

    st.title("UniPath Vietnam")
    st.write(
        "Backtest of five cutoff-forecasting methods: B1, B2 and PM on 2023–2026; "
        "Ridge and Hybrid on 2024–2026."
    )
    st.info(DISCLAIMER_TEXT)

    # Load read-only bundles from data/app/
    with st.spinner("Loading backtest data..."):
        forecasts_res = data_loader.load_forecasts()
        cutoffs_res = data_loader.load_cutoffs()
        percentile_res = data_loader.load_percentile_tables()
        results_res = data_loader.load_results()
        rq2_bundle = data_loader.load_rq2_bundle()
        rq3_bundle = data_loader.load_rq3_bundle()
        meta_res = data_loader.load_metadata()

    if not forecasts_res.error and isinstance(forecasts_res.data, pd.DataFrame):
        forecasts = forecasts_res.data
        st.caption(
            f"Covers {forecasts['program_id'].nunique()} programs at "
            f"{forecasts['university'].nunique()} universities"
        )

    # 2. Pill-style Navigation Tabs
    t_program, t_overall, t_about = st.tabs(
        ["Program explorer", "Overall results", "About"]
    )

    with t_program:
        tab1.render_tab1(forecasts_res, cutoffs_res, percentile_res)

    with t_overall:
        tab2.render_tab2(results_res, rq2_bundle, rq3_bundle)

    with t_about:
        tab2.render_about(forecasts_res)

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
