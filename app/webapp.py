"""UniPath Vietnam Streamlit App Shell (Step 8, V5 Spec)."""

from __future__ import annotations

import html

import streamlit as st

try:
    from app import data_loader
    from app.ui_constants import DISCLAIMER_TEXT
except ModuleNotFoundError:  # when Streamlit puts app/ on sys.path
    import data_loader  # type: ignore[no-redef]
    from ui_constants import DISCLAIMER_TEXT  # type: ignore[no-redef]

try:
    from app import tab1  # type: ignore[attr-defined]
except (ImportError, ModuleNotFoundError):
    try:
        import tab1  # type: ignore[no-redef]
    except ModuleNotFoundError:
        tab1 = None  # type: ignore[assignment]

try:
    from app import tab2  # type: ignore[attr-defined]
except (ImportError, ModuleNotFoundError):
    try:
        import tab2  # type: ignore[no-redef]
    except ModuleNotFoundError:
        tab2 = None  # type: ignore[assignment]

_PAGE_CSS = """
    <style>
      .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
        max-width: 1200px;
      }
      .unipath-header {
        margin-bottom: 0.75rem;
      }
      .unipath-title {
        font-size: 1.9rem;
        font-weight: 700;
        color: #1E293B;
        margin: 0;
        line-height: 1.2;
      }
      .unipath-subtitle {
        font-size: 0.98rem;
        color: #475569;
        margin: 0.25rem 0 0.75rem 0;
      }
      .unipath-disclaimer {
        background-color: #FDF3E7;
        border-left: 4px solid #E8935E;
        color: #7C2D12;
        padding: 0.7rem 1rem;
        border-radius: 6px;
        font-size: 0.95rem;
        font-weight: 600;
        margin-bottom: 1.25rem;
      }
      .unipath-footer {
        margin-top: 2.5rem;
        padding-top: 0.85rem;
        border-top: 1px solid #E2E8F0;
        color: #64748B;
        font-size: 0.82rem;
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem 1.5rem;
        justify-content: space-between;
      }
      @media (max-width: 640px) {
        .unipath-title { font-size: 1.45rem; }
        .unipath-disclaimer { font-size: 0.88rem; padding: 0.6rem 0.8rem; }
      }
    </style>
"""


def _configure_page() -> None:
    st.set_page_config(
        page_title="UniPath Vietnam — Cutoff Backtest Explorer",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.markdown(_PAGE_CSS, unsafe_allow_html=True)


def _render_header() -> None:
    st.markdown(
        f"""
        <div class="unipath-header">
          <h1 class="unipath-title">UniPath Vietnam — Cutoff Backtest Explorer</h1>
          <p class="unipath-subtitle">
            Read-only explorer of 2023–2026 university admission cutoff backtests across 5 forecasting methods.
          </p>
          <div class="unipath-disclaimer">{html.escape(DISCLAIMER_TEXT)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_footer(meta_res: data_loader.LoadResult) -> None:
    if meta_res.error or not isinstance(meta_res.data, dict):
        msg = html.escape(meta_res.error or "Metadata unavailable.")
        st.markdown(
            f'<div class="unipath-footer"><span>Metadata warning: {msg}</span></div>',
            unsafe_allow_html=True,
        )
        return

    meta = meta_res.data
    commit = html.escape(str(meta.get("commit", "unknown"))[:10])
    exported_at = html.escape(str(meta.get("exported_at", "unknown")))
    dirty_note = " · Dev build (uncommitted export)" if meta.get("dirty") else ""
    st.markdown(
        f"""
        <div class="unipath-footer">
          <span>Read-only snapshot from <code>data/app/</code></span>
          <span>Commit: <code>{commit}</code> · Exported: {exported_at}{dirty_note}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    _configure_page()
    _render_header()
    meta_res = data_loader.load_metadata()

    tab_program, tab_overall = st.tabs(["By program", "Overall results"])

    with tab_program:
        forecasts_res = data_loader.load_forecasts()
        cutoffs_res = data_loader.load_cutoffs()
        percentile_res = data_loader.load_percentile_tables()
        if tab1 is not None:
            tab1.render_tab1(forecasts_res, cutoffs_res, percentile_res)
        else:
            for res in (forecasts_res, cutoffs_res, percentile_res):
                if res.error:
                    st.error(res.error)
            st.info("By program explorer is ready for Tab 1 integration.")

    with tab_overall:
        results_res = data_loader.load_results()
        rq2_bundle = data_loader.load_rq2_bundle()
        rq3_bundle = data_loader.load_rq3_bundle()
        if tab2 is not None:
            tab2.render_tab2(results_res, rq2_bundle, rq3_bundle)
        else:
            if results_res.error:
                st.error(results_res.error)
            for res in (*rq2_bundle.values(), *rq3_bundle.values()):
                if res.error:
                    st.error(res.error)
            st.info("Overall results explorer is ready for Tab 2 integration.")

    _render_footer(meta_res)


if __name__ == "__main__":
    main()
