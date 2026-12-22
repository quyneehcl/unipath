"""Overview tab: the research question, how percentile mapping works, and the three answers.

Every number here is read from the exported files in data/app/; nothing is hard-coded.
"""
from __future__ import annotations

from html import escape

import pandas as pd
import streamlit as st

try:
    from app import charts, data_loader, tab1_logic
    from app.ui_constants import combo_full_label, format_number
except ModuleNotFoundError:  # streamlit run app/webapp.py adds app/ to sys.path
    import charts  # type: ignore[no-redef]
    import data_loader  # type: ignore[no-redef]
    import tab1_logic  # type: ignore[no-redef]
    from ui_constants import combo_full_label, format_number  # type: ignore[no-redef]

CHART_CONFIG = {"displayModeBar": False}


def _frame(result: data_loader.LoadResult | None) -> pd.DataFrame | None:
    if result is None or result.error or not isinstance(result.data, pd.DataFrame):
        return None
    return result.data


def _main_value(results: pd.DataFrame, test_set: str, period: str, method: str,
                metric: str) -> pd.Series | None:
    rows = results.loc[
        results["analysis"].eq("main") & results["test_set"].eq(test_set)
        & results["subset"].eq("all") & results["period"].eq(period)
        & results["year"].astype(str).eq("all") & results["field"].eq("all")
        & results["method"].eq(method) & results["metric"].eq(metric)
    ]
    return None if rows.empty else rows.iloc[0]


def _num(row: pd.Series | None, column: str = "value", digits: int = 3) -> str:
    if row is None or pd.isna(row[column]):
        return "N/A"
    return format_number(float(row[column]), digits=digits)


def _ci(row: pd.Series | None, digits: int = 2) -> str:
    if row is None or pd.isna(row["ci_lo"]) or pd.isna(row["ci_hi"]):
        return "interval unavailable"
    return (f"95% CI {format_number(float(row['ci_lo']), digits=digits)} to "
            f"{format_number(float(row['ci_hi']), digits=digits)}")


def _finding(label: str, question: str, answer: str, figure: str, figure_label: str) -> str:
    return (
        '<div class="up-finding">'
        f'<div class="up-q"><small>{escape(label)}</small>{escape(question)}</div>'
        f'<div class="up-a">{answer}</div>'
        f'<div><div class="up-fig">{escape(figure)}</div>'
        f'<div class="up-fig-label">{escape(figure_label)}</div></div>'
        "</div>"
    )


def _render_how_it_works(forecasts: pd.DataFrame | None,
                         percentiles: pd.DataFrame | None) -> None:
    st.subheader("How percentile mapping works")
    if forecasts is None or percentiles is None:
        st.caption("The worked example needs the forecast and percentile files in data/app/.")
        return
    try:
        _, program_id, combo, year = tab1_logic.pick_default_selection(forecasts)
    except (ValueError, KeyError):
        st.caption("No worked example is available in the exported data.")
        return
    pm_years = forecasts.loc[
        forecasts["method"].eq("PM") & forecasts["program_id"].eq(program_id)
        & forecasts["combo"].eq(combo) & forecasts["pred"].notna()
    ]
    years = sorted(int(y) for y in pd.to_numeric(pm_years["year"], errors="coerce").dropna().unique())
    left, right = st.columns([1, 1.45], gap="large")
    with right:
        if len(years) > 1:
            year = st.select_slider(
                "Year",
                options=years,
                value=int(year) if int(year) in years else years[-1],
                key="overview_example_year",
                help="Move through the years to watch the curves and the cutoff shift.",
            )
        pm_row = data_loader.pm_row(forecasts, int(year), program_id, combo)
        if pm_row is None or pd.isna(pm_row.get("p_prev")):
            st.caption("No worked example is available for this year.")
            return
        try:
            st.plotly_chart(charts.build_pm_story_chart(pm_row, percentiles),
                            width="stretch", config=CHART_CONFIG, key="overview-pm")
        except ValueError as error:
            st.caption(f"The example chart is unavailable: {error}")

    share = f"{float(pm_row['p_prev']):.2%}"
    prev_year, this_year = int(pm_row["prev_year"]), int(pm_row["year"])
    steps = (
        f"<li><b>Place last year's cutoff.</b> In {prev_year} the cutoff "
        f"{float(pm_row['prev_cutoff']):.2f} sat at the top {share} of "
        f"national {escape(str(pm_row['prev_combo']))} scores.</li>"
        f"<li><b>Keep the same percentile.</b> Assume the cutoff again sits at the top "
        f"<span class='up-pm'>{share}</span> of national scores. This is a position in the "
        f"score distribution, not the share of applicants a program admits.</li>"
        f"<li><b>Read this year's score.</b> In {this_year} the top {share} of national scores starts at "
        f"<span class='up-pm'>{float(pm_row['pred']):.2f}</span>, so that is the forecast. "
        f"The published cutoff was {float(pm_row['cutoff']):.2f}.</li>"
    )
    with left:
        st.markdown(
            f"<p class='up-note'>Worked example: {escape(str(pm_row['university']))}, "
            f"{escape(str(pm_row['program_name']))}, "
            f"{escape(combo_full_label(str(pm_row['combo'])))}.</p>"
            f"<ol class='up-steps'>{steps}</ol>",
            unsafe_allow_html=True,
        )


def _render_findings(results: pd.DataFrame | None, mae_by_year: pd.DataFrame | None) -> None:
    st.subheader("What we found")
    if results is None:
        st.caption("Results are unavailable: data/app/results.csv could not be loaded.")
        return
    pm1 = _main_value(results, "RQ1", "2023-2026", "PM", "MAE")
    b1 = _main_value(results, "RQ1", "2023-2026", "B1", "MAE")
    b2 = _main_value(results, "RQ1", "2023-2026", "B2", "MAE")
    pm_b1 = _main_value(results, "RQ1", "2023-2026", "PM - B1", "diff_MAE")
    hyb_pm = _main_value(results, "RQ3", "2024-2026", "Hybrid - PM", "diff_MAE")
    ridge = _main_value(results, "RQ3", "2024-2026", "Ridge", "MAE")
    pm3 = _main_value(results, "RQ3", "2024-2026", "PM", "MAE")
    ridge_pm = _main_value(results, "RQ3", "2024-2026", "Ridge - PM", "diff_MAE")

    yearly = {}
    if mae_by_year is not None:
        pm_years = mae_by_year.loc[mae_by_year["method"].eq("PM")]
        yearly = {int(y): float(v) for y, v in zip(pm_years["year"], pm_years["MAE"])}
    peak = (format_number(yearly[2025], digits=2) if 2025 in yearly else "N/A")
    before = (format_number(yearly[2024], digits=2) if 2024 in yearly else "N/A")

    rows = [
        _finding(
            "RQ1", "Is percentile mapping more accurate than reusing past cutoffs?",
            "<b>Not clearly.</b> PM has the lowest average error over 2023–2026 "
            f"({_num(pm1)} points against {_num(b2)} for B2 and {_num(b1)} for B1), but the "
            f"gap to B1 is within the margin of error ({_ci(pm_b1)}). PM does better when a "
            "cutoff keeps its rank among candidates and when a school changes its formula.",
            _num(pm1, digits=2), "PM's mean absolute error, points on a 30-point scale",
        ),
        _finding(
            "RQ2", "Did forecast errors increase in 2025?",
            f"<b>Yes, for all five methods.</b> PM's error rose from {before} in 2024 to {peak} "
            "in 2025, the first year of the new exam, and fell back in 2026. PM's largest "
            "errors occurred in B00 (Mathematics, Chemistry, Biology), which also saw the "
            "steepest decline in candidate numbers. The backtest cannot isolate the effect "
            "of the exam reform.",
            peak, f"PM's mean absolute error in 2025 (2024: {before})",
        ),
        _finding(
            "RQ3", "Does machine learning improve the forecast?",
            "<b>Not shown.</b> Correcting PM with a learned model (Hybrid) lowers the error "
            f"only slightly, within the margin of error ({_ci(hyb_pm)}). A model trained on its "
            f"own (Ridge) had a higher observed error than PM ({_num(ridge)} against "
            f"{_num(pm3)}), but the 95% confidence interval for the difference included zero "
            f"({_ci(ridge_pm, digits=3)}).",
            _num(hyb_pm, digits=3), "Hybrid minus PM, mean absolute error (2024–2026)",
        ),
    ]
    st.markdown("".join(rows), unsafe_allow_html=True)


def render_overview(
    forecasts_res: data_loader.LoadResult,
    percentile_res: data_loader.LoadResult,
    results_res: data_loader.LoadResult,
    rq2_bundle: dict[str, data_loader.LoadResult],
) -> None:
    forecasts = _frame(forecasts_res)
    st.markdown(
        "<div class='up-hero'><h1>Can last year's rank predict this year's cutoff?</h1>"
        "<p class='up-lede'>A university cutoff marks the score of the last admitted student. "
        "<span class='up-pm'>Percentile mapping (PM)</span> assumes that a program's cutoff "
        "stays at a similar percentile from year to year. We calculate that percentile using "
        "national exam scores for the relevant subject combination and the program's scoring "
        "formula for each year. We tested it against simpler rules and machine "
        "learning on past admission years.</p></div>",
        unsafe_allow_html=True,
    )
    _render_how_it_works(forecasts, _frame(percentile_res))
    _render_findings(_frame(results_res), _frame(rq2_bundle.get("mae_by_year")))
    if forecasts is not None:
        st.markdown(
            f"<p class='up-note'>Backtest on {forecasts['program_id'].nunique()} programs at "
            f"{forecasts['university'].nunique()} universities in "
            f"{forecasts['field'].nunique()} fields, admission years 2023–2026. These are "
            "past results, not a forecast for the next admission year. Pick any program in "
            "<b>Explore a program</b>; full tables and checks are under <b>Results</b>.</p>",
            unsafe_allow_html=True,
        )
