"""UniPath Vietnam — Read-only Streamlit Frontend (Step 8, V5)."""

from __future__ import annotations

import streamlit as st

try:
    from app import data_loader
    from app.ui_constants import DISCLAIMER_TEXT
except ModuleNotFoundError:  # streamlit run app/webapp.py adds app/ to sys.path
    import data_loader  # type: ignore[no-redef]
    from ui_constants import DISCLAIMER_TEXT  # type: ignore[no-redef]


def _show_data_result(label: str, result: data_loader.LoadResult) -> None:
    if result.error:
        st.error(f"{label}: {result.error}")
    elif result.data is None:
        st.error(f"{label}: no data returned.")
    else:
        st.success(f"{label}: loaded {len(result.data):,} rows.")


def main() -> None:
    st.set_page_config(
        page_title="UniPath Vietnam — Cutoff Backtest (2023–2026)",
        page_icon="🎓",
        layout="wide",
        initial_sidebar_state="collapsed",
    )

    st.title("UniPath Vietnam")
    st.write("Compare five methods' 2023–2026 admission cutoff backtests.")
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

    # 2. Pill-style Navigation Tabs
    t_program, t_overall = st.tabs(["By program", "Overall results"])

    with t_program:
        st.subheader("Program explorer")
        _show_data_result("Forecasts", forecasts_res)
        _show_data_result("Cutoff history", cutoffs_res)
        _show_data_result("Percentile tables", percentile_res)

    with t_overall:
        st.subheader("Overall results")
        _show_data_result("Evaluation results", results_res)
        for name, result in rq2_bundle.items():
            _show_data_result(f"RQ2 {name.replace('_', ' ')}", result)
        for name, result in rq3_bundle.items():
            _show_data_result(f"RQ3 {name.replace('_', ' ')}", result)

    if meta_res.error or not isinstance(meta_res.data, dict):
        st.caption(
            "Metadata unavailable (data/app/metadata.json missing or invalid).")
    else:
        commit = str(meta_res.data.get("commit", "unknown"))
        exported_at = str(meta_res.data.get("exported_at", "unknown"))
        st.caption(f"Snapshot commit: {commit} | Exported: {exported_at}")


if __name__ == "__main__":
    main()


def inject_custom_css() -> None:
    st.markdown(
        """
        <style>
        /* Import clean humanist font */
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            color: #1F2937;
        }

        /* Compact container with balanced whitespace */
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 3rem;
            max-width: 1080px;
        }

        /* Top disclaimer banner */
        .unipath-disclaimer {
            background-color: #FDF3E7;
            border-left: 4px solid #E8935E;
            padding: 0.65rem 1rem;
            border-radius: 6px;
            font-size: 0.9rem;
            color: #7C2D12;
            margin: 0.5rem 0 1.25rem 0;
        }

        /* Warning panel (F5) */
        .unipath-warning-box {
            background-color: #FFFBEB;
            border: 1px solid #FDE68A;
            border-left: 4px solid #D97706;
            border-radius: 8px;
            padding: 0.85rem 1rem;
            margin: 0.75rem 0 1.25rem 0;
        }
        .unipath-warning-title {
            font-weight: 600;
            font-size: 0.92rem;
            color: #92400E;
            margin-bottom: 0.35rem;
        }

        /* Footnote / Scale pill */
        .unipath-pill-note {
            display: inline-block;
            background-color: #EEF2FF;
            color: #1E3A8A;
            padding: 0.25rem 0.65rem;
            border-radius: 999px;
            font-size: 0.8rem;
            margin-right: 0.75rem;
        }

        /* KPI cards (F6) */
        .unipath-kpi-card {
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 10px;
            padding: 1rem 1.15rem;
            height: 100%;
        }
        .unipath-kpi-card.is-best {
            border-color: #2E8B7E;
            background: #F4FBF9;
        }
        .unipath-kpi-badge {
            display: inline-block;
            background: #2E8B7E;
            color: #FFFFFF;
            font-size: 0.7rem;
            font-weight: 600;
            padding: 0.12rem 0.45rem;
            border-radius: 999px;
            margin-left: 0.4rem;
            vertical-align: middle;
        }
        .unipath-kpi-value {
            font-size: 1.65rem;
            font-weight: 700;
            color: #111827;
            margin: 0.2rem 0;
        }
        .unipath-kpi-sub {
            font-size: 0.8rem;
            color: #6B7280;
        }

        /* Horizontal scroll wrapper for F2 table on mobile */
        .unipath-table-scroll {
            width: 100%;
            overflow-x: auto;
            -webkit-overflow-scrolling: touch;
        }

        /* Footer */
        .unipath-footer {
            margin-top: 2.5rem;
            padding-top: 0.75rem;
            border-top: 1px solid #E5E7EB;
            font-size: 0.8rem;
            color: #6B7280;
        }

        /* Mobile tweaks (~375px) */
        @media (max-width: 640px) {
            .block-container {
                padding-left: 0.9rem;
                padding-right: 0.9rem;
            }
            .unipath-kpi-value {
                font-size: 1.35rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
