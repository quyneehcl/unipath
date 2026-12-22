"""Streamlit UI for the overall-results, RQ2, and About views."""
from __future__ import annotations

from html import escape

import pandas as pd
import streamlit as st

try:
    from app import about_content, charts, data_loader, tab2_logic
    from app.ui_constants import (
        METRIC_LABELS,
        METHOD_ORDER,
        RIDGE_HYBRID_SENSITIVITY_NOTE,
        RQ1_RQ3_NO_COMPARE_NOTE,
        RQ2_2025_NOTE,
        RQ2_B00_NOTE,
        METRIC_HELP,
        combo_full_label,
        field_label,
        format_number,
        method_label,
    )
except ModuleNotFoundError:  # streamlit run app/webapp.py adds app/ to sys.path
    import about_content
    import charts
    import data_loader
    import tab2_logic
    from ui_constants import (
        METRIC_LABELS,
        METHOD_ORDER,
        RIDGE_HYBRID_SENSITIVITY_NOTE,
        RQ1_RQ3_NO_COMPARE_NOTE,
        RQ2_2025_NOTE,
        RQ2_B00_NOTE,
        METRIC_HELP,
        combo_full_label,
        field_label,
        format_number,
        method_label,
    )


_RESULT_COLUMNS = {
    "analysis", "test_set", "subset", "period", "year", "field", "method", "metric",
    "value", "ci_lo", "ci_hi", "significant", "n",
}
_RQ2_COLUMNS = {
    "mae_by_year": {"year", "method", "n", "MAE", "ci_lo", "ci_hi"},
    "by_combo": {"year", "combo_group", "method", "n", "abs_dlogN", "MAE"},
    "regression": {
        "sample", "method", "year", "n_groups", "x_range", "slope", "intercept",
    },
    "rows": {"year", "method", "abs_dlogN", "abs_err"},
    "combo_stats": {"year", "dist_id", "combo", "scale", "N", "mean_30"},
}
_RQ3_COLUMNS = {
    "summary": _RESULT_COLUMNS,
    "coef_importance": {"Hybrid", "Ridge"},
}
_RQ1_PERIODS = ("2023-2026", "2023-2024", "2025-2026")


def _result_frame(
    result: data_loader.LoadResult | None,
    label: str,
    required: set[str],
) -> pd.DataFrame | None:
    if result is None:
        st.error(f"{label}: no result returned.")
        return None
    if result.error:
        st.error(f"{label}: {result.error}")
        return None
    if not isinstance(result.data, pd.DataFrame):
        st.error(f"{label}: no data returned.")
        return None
    missing = sorted(required - set(result.data.columns))
    if missing:
        st.error(f"{label}: missing column(s): {', '.join(missing)}.")
        return None
    return result.data


def _bundle_frame(
    bundle: dict[str, data_loader.LoadResult],
    name: str,
    label: str,
    required: set[str],
) -> pd.DataFrame | None:
    return _result_frame(bundle.get(name), label, required)


def _filtered_results(
    results: pd.DataFrame,
    *,
    analysis: str,
    test_set: str,
    subset: str,
    period: str,
    field: str = "all",
) -> pd.DataFrame | None:
    try:
        return tab2_logic.filter_results(
            results,
            analysis=analysis,
            test_set=test_set,
            subset=subset,
            period=period,
            year="all",
            field=field,
        )
    except ValueError as error:
        st.error(f"Evaluation results: {error}")
        return None


def _render_metric_table(rows: pd.DataFrame, methods: tuple[str, ...], label: str) -> None:
    points = rows.loc[rows["ci_lo"].isna()]
    if points.empty:
        st.info(f"No point estimates available for {label}.")
        return
    try:
        table = tab2_logic.build_eval_table(points, methods=methods)
    except ValueError as error:
        st.error(f"{label}: {error}")
        return
    table["method"] = table["method"].map(method_label)
    st.dataframe(
        table.rename(columns={"method": "Method", **METRIC_LABELS}),
        width="stretch",
        hide_index=True,
        column_config={
            METRIC_LABELS[key]: st.column_config.TextColumn(help=text)
            for key, text in METRIC_HELP.items()
        },
    )


def _render_highest_mae(
    rows: pd.DataFrame,
    *,
    group_columns: tuple[str, ...],
    label: str,
) -> None:
    highest = tab2_logic.rq2_highest_mae(rows, group_columns=group_columns)
    if highest.empty:
        return
    details = []
    for _, row in highest.iterrows():
        group = ", ".join(str(row[column]) for column in group_columns)
        sample_size = pd.to_numeric(pd.Series([row["n"]]), errors="coerce").iloc[0]
        if pd.notna(sample_size):
            sample_size = float(sample_size)
        n_text = (
            f"n={int(sample_size)}" if pd.notna(sample_size) and sample_size.is_integer()
            else f"n={sample_size:g}" if pd.notna(sample_size)
            else "n unavailable"
        )
        details.append(
            f"{method_label(str(row['method']))}, {group}: "
            f"{format_number(float(row['MAE']), digits=3)} ({n_text})"
        )
    st.caption(f"{label}: " + "; ".join(details))


def _technical() -> bool:
    """Technical view adds full tables, confidence intervals and checks."""
    return bool(st.session_state.get("view_technical", False))


_ROBUSTNESS = (
    ("drop_flag_cert2", "Without rows where certificate bonus points are added to the cutoff"),
    ("drop_composite2026", "Without the six 2026 composite-score cutoffs"),
)
_SUBGROUPS = (
    ("flag_cert0", "Schools that do not use language certificates"),
    ("flag_cert1", "Certificates converted into the English score"),
    ("flag_cert2", "Certificate bonus points added to the cutoff"),
    ("formula_change1", "Rows where the admission formula or scale changed"),
)


def _render_ci_chart(results: pd.DataFrame, test_set: str, period: str) -> None:
    main_rows = _filtered_results(
        results, analysis="main", test_set=test_set, subset="all", period=period
    )
    sensitivity_rows = _filtered_results(
        results,
        analysis="sensitivity",
        test_set=test_set,
        subset="cluster_university",
        period=period,
    )
    if main_rows is None or sensitivity_rows is None:
        return
    main_ci = main_rows.loc[main_rows["metric"].eq("diff_MAE") & main_rows["ci_lo"].notna()]
    sensitivity_ci = sensitivity_rows.loc[
        sensitivity_rows["metric"].eq("diff_MAE") & sensitivity_rows["ci_lo"].notna()
    ]
    if main_ci.empty and sensitivity_ci.empty:
        st.caption(f"No confidence intervals are stored for {test_set}, {period}.")
        return
    try:
        st.plotly_chart(
            charts.build_forest_plot(main_ci, sensitivity_ci),
            width="stretch",
            key=f"tab2-forest-{test_set}-{period}",
        )
        st.caption(
            "A negative difference means the first method has the smaller error. "
            "An interval that crosses 0 means the difference is within the margin of error."
        )
    except ValueError as error:
        st.error(f"{test_set} confidence intervals: {error}")


def _render_detail_expanders(
    results: pd.DataFrame, test_set: str, period: str, methods: tuple[str, ...]
) -> None:
    with st.expander("Robustness checks"):
        for subset, title in _ROBUSTNESS:
            st.markdown(f"**{title}**")
            rows = _filtered_results(
                results, analysis="robustness", test_set=test_set, subset=subset, period=period
            )
            if rows is not None:
                _render_metric_table(rows, methods, title)

    with st.expander("Subgroups (descriptive only)"):
        st.caption("Small groups; read these as description, not as tests.")
        for subset, title in _SUBGROUPS:
            st.markdown(f"**{title}**")
            rows = _filtered_results(
                results, analysis="descriptive", test_set=test_set, subset=subset, period=period
            )
            if rows is not None:
                _render_metric_table(rows, methods, title)

    with st.expander("By field (descriptive only)"):
        field_names = sorted(results["field"].dropna().astype(str).unique())
        rendered_fields = 0
        for field in field_names:
            rows = _filtered_results(
                results,
                analysis="by_field",
                test_set=test_set,
                subset="all",
                period=period,
                field=field,
            )
            if rows is not None and not rows.empty:
                rendered_fields += 1
                st.markdown(f"**{field_label(field)}**")
                _render_metric_table(rows, methods, f"{field_label(field)} subgroup")
        if rendered_fields == 0:
            st.caption(f"No by-field results for {test_set}, period {period}.")


def _render_rq_section(
    results: pd.DataFrame, test_set: str, period: str, methods: tuple[str, ...]
) -> bool:
    main_rows = _filtered_results(
        results, analysis="main", test_set=test_set, subset="all", period=period
    )
    if main_rows is None:
        return False
    if main_rows.empty:
        st.info(f"No evaluation results for {test_set}, period {period}.")
        return False
    if test_set == "RQ3":
        try:
            blocker = tab2_logic.check_rq3_equal_n(main_rows)
        except ValueError as error:
            st.error(f"RQ3 rendering blocked: {error}")
            return False
        if blocker:
            st.error(blocker)
            return False
    st.markdown(
        f"<p class='up-takeaway'>{escape(tab2_logic.build_rq_conclusion(main_rows, test_set=test_set))}</p>",
        unsafe_allow_html=True,
    )
    if _technical():
        _render_metric_table(main_rows, methods, f"{test_set} {period}")
        _render_ci_chart(results, test_set, period)
    else:
        points = main_rows.loc[main_rows["ci_lo"].isna()]
        try:
            st.plotly_chart(
                charts.build_mae_bars(points, methods),
                width="stretch",
                key=f"tab2-bars-{test_set}-{period}",
                config={"displayModeBar": False},
            )
        except ValueError as error:
            st.caption(str(error))
        st.caption("Switch on Technical details (top right) for intervals, checks and subgroups.")
    return True


def _render_rq1(results: pd.DataFrame,
                stability_res: data_loader.LoadResult | None = None) -> None:
    st.subheader("Is PM more accurate than reusing past cutoffs?")
    st.caption(
        "B1, B2 and PM on the main rows: 36 programs a year. "
        + RQ1_RQ3_NO_COMPARE_NOTE
    )
    period = st.segmented_control(
        "Test years",
        _RQ1_PERIODS,
        default=_RQ1_PERIODS[0],
        format_func=lambda value: value.replace("-", "–"),
        key="tab2_rq1_period",
    ) or _RQ1_PERIODS[0]
    if not _render_rq_section(results, "RQ1", period, METHOD_ORDER[:3]):
        return
    st.markdown("#### When does PM win?")
    st.markdown(
        "PM assumes a cutoff keeps its rank among candidates. Splitting the 2023–2026 rows "
        "by how far the cutoff's percentile actually moved shows that the assumption decides "
        "the result: PM is clearly best when the rank holds and worst when it moves."
    )
    stability = stability_res.data if stability_res is not None and not stability_res.error else None
    if isinstance(stability, pd.DataFrame):
        try:
            st.plotly_chart(
                charts.build_stability_chart(stability),
                width="stretch",
                key="tab2-rq1-stability",
                config={"displayModeBar": False},
            )
            st.caption(
                "The shift uses the published cutoff, so it explains errors after the fact; "
                "it cannot tell in advance which method to use. 2023–2026, n = 142."
            )
        except ValueError as error:
            st.caption(f"Stability chart unavailable: {error}")
    else:
        st.caption("Stability chart unavailable: data/app/rq1_stability.csv could not be loaded.")
    if _technical():
        _render_detail_expanders(results, "RQ1", period, METHOD_ORDER[:3])


def _render_rq3(results: pd.DataFrame, rq3_bundle: dict[str, data_loader.LoadResult]) -> None:
    st.subheader("Does machine learning improve the forecast?")
    st.caption(
        "All five methods on 2024–2026 (n = 108). Ridge and Hybrid need earlier years to "
        "train, so they start in 2024."
    )
    if not _render_rq_section(results, "RQ3", "2024-2026", METHOD_ORDER):
        return
    st.caption(RIDGE_HYBRID_SENSITIVITY_NOTE)
    st.markdown("#### What the models learned")
    st.markdown(
        "Averaged over the three test years, the largest standardised coefficients are on "
        "last year's cutoff and its percentile, plus the top-10% score change for Ridge and "
        "the PM forecast for Hybrid. These averages mostly reflect 2026: in 2024 and 2025 "
        "every coefficient was below 0.05, so both models were close to their base forecast "
        "plus a constant. The features are correlated, so coefficient size should not be read "
        "as feature importance."
    )
    coefficients = _bundle_frame(
        rq3_bundle,
        "coef_importance",
        "RQ3 coefficient importance",
        _RQ3_COLUMNS["coef_importance"],
    )
    if coefficients is not None and not coefficients.empty:
        try:
            st.plotly_chart(
                charts.build_coef_chart(coefficients),
                width="stretch",
                key="tab2-rq3-coef",
                config={"displayModeBar": False},
            )
            field_rows = coefficients.loc[
                [i for i in coefficients.index if str(i).startswith("field_")]
            ]
            field_max = float(field_rows.max().max()) if not field_rows.empty else float("nan")
            st.caption(
                "Average absolute standardised coefficient over the three test years. The six "
                f"field indicators are each at most {field_max:.2f}. Small training sets "
                "(71–140 rows) and strong regularisation in 2024–2025 make these indicative only."
            )
        except ValueError as error:
            st.caption(f"Coefficient chart unavailable: {error}")
    if not _technical():
        return
    _render_detail_expanders(results, "RQ3", "2024-2026", METHOD_ORDER)
    with st.expander("All RQ3 summary rows"):
        summary = _bundle_frame(rq3_bundle, "summary", "RQ3 summary", _RQ3_COLUMNS["summary"])
        if summary is not None and not summary.empty:
            summary_display = summary.copy()
            summary_display["method"] = summary_display["method"].map(method_label)
            summary_display["metric"] = summary_display["metric"].replace(METRIC_LABELS)
            st.dataframe(
                summary_display.rename(columns={"method": "Method", "metric": "Metric"}),
                width="stretch",
                hide_index=True,
            )


def _render_rq2(
    results: pd.DataFrame | None,
    rq2_bundle: dict[str, data_loader.LoadResult],
    percentile_res: data_loader.LoadResult | None = None,
) -> None:
    st.subheader("Did forecast errors increase in 2025?")
    st.caption("Main rows only: 36 programs a year. Descriptive analysis, no significance tests.")
    mae_by_year = _bundle_frame(
        rq2_bundle, "mae_by_year", "RQ2 MAE by year", _RQ2_COLUMNS["mae_by_year"]
    )
    combo_df = _bundle_frame(
        rq2_bundle, "by_combo", "RQ2 by combination", _RQ2_COLUMNS["by_combo"]
    )
    regression_df = _bundle_frame(
        rq2_bundle, "regression", "RQ2 regression", _RQ2_COLUMNS["regression"]
    )
    rows_df = _bundle_frame(rq2_bundle, "rows", "RQ2 row-level data", _RQ2_COLUMNS["rows"])

    st.markdown("#### Errors jumped in 2025")
    if mae_by_year is not None and not mae_by_year.empty:
        try:
            lines = tab2_logic.rq2_mae_lines(mae_by_year, results, include_ml=results is not None)
            st.plotly_chart(charts.build_year_lines(lines), width="stretch",
                            key="tab2-rq2-years-simple", config={"displayModeBar": False})
            st.caption(
                "Average miss of PM and B1 on the 36 main programs each year. Year by year the "
                "PM − B1 gap is within the margin of error."
            )
        except ValueError as error:
            st.error(f"RQ2 MAE by year: {error}")

    st.markdown("#### PM missed most where the candidate pool changed most")
    if combo_df is not None and not combo_df.empty:
        try:
            st.plotly_chart(charts.build_combo_bars(combo_df), width="stretch",
                            key="tab2-rq2-combos", config={"displayModeBar": False})
            st.caption(
                "2025 only. With four combinations this is a pattern, not a test; B00 alone "
                "drives most of it, and all six B00 programs are in Health."
            )
        except ValueError as error:
            st.error(f"RQ2 combination chart: {error}")

    _render_rq2_distribution(rq2_bundle, percentile_res)

    if not _technical():
        return
    st.markdown("#### Technical detail")
    if mae_by_year is not None and not mae_by_year.empty:
        try:
            lines = tab2_logic.rq2_mae_lines(mae_by_year, results, include_ml=results is not None)
            differences = tab2_logic.rq2_mae_diff(mae_by_year)
            with st.expander("All methods by year, with the PM − B1 interval"):
                st.plotly_chart(charts.build_rq2_mae_chart(lines, differences),
                                width="stretch", key="tab2-rq2-years")
                _render_highest_mae(mae_by_year, group_columns=("year",),
                                    label="Highest yearly MAE")
        except ValueError as error:
            st.error(f"RQ2 MAE by year: {error}")
    if combo_df is not None and regression_df is not None and not combo_df.empty \
            and not regression_df.empty:
        try:
            slopes = tab2_logic.rq2_slopes(regression_df)
            with st.expander("Error against candidate-pool change, with slopes"):
                st.plotly_chart(charts.build_rq2_2025_chart(combo_df, slopes),
                                width="stretch", key="tab2-rq2-2025")
                _render_highest_mae(combo_df, group_columns=("year", "combo_group"),
                                    label="Highest combination MAE")
                st.caption(RQ2_B00_NOTE)
            with st.expander("All years by combination"):
                st.caption(RQ2_2025_NOTE)
                show_rows = st.checkbox("Show individual programs", value=False,
                                        disabled=rows_df is None, key="tab2_rq2_show_rows")
                st.plotly_chart(
                    charts.build_rq2_combo_scatter(combo_df, slopes, rows_df, show_rows=show_rows),
                    width="stretch", key="tab2-rq2-scatter",
                )
        except ValueError as error:
            st.error(f"RQ2 combination chart: {error}")

    with st.expander("Candidate counts and mean scores by combination"):
        stats = _bundle_frame(
            rq2_bundle, "combo_stats", "RQ2 combination statistics",
            _RQ2_COLUMNS["combo_stats"],
        )
        if stats is not None and not stats.empty:
            try:
                st.plotly_chart(
                    charts.build_rq2_combo_stats_chart(stats),
                    width="stretch",
                    key="tab2-rq2-stats",
                )
            except ValueError as error:
                st.error(f"RQ2 combination statistics: {error}")


def _render_rq2_distribution(
    rq2_bundle: dict[str, data_loader.LoadResult],
    percentile_res: data_loader.LoadResult | None,
) -> None:
    st.markdown("#### Who sat each combination changed")
    st.markdown(
        "From 2025 candidates chose their own subjects, so far fewer took every subject of "
        "the old combinations. Pick a combination to compare who sat it in 2024 and 2025."
    )
    stats = _bundle_frame(
        rq2_bundle, "combo_stats", "RQ2 combination statistics", _RQ2_COLUMNS["combo_stats"]
    )
    percentiles = (percentile_res.data if percentile_res is not None
                   and isinstance(percentile_res.data, pd.DataFrame) else None)
    if stats is None or percentiles is None:
        st.caption("Distribution chart unavailable: percentile or combination data missing.")
        return
    combo = st.segmented_control(
        "Combination",
        ("A00", "B00", "C00", "D01"),
        default="B00",
        key="tab2_rq2_combo",
    ) or "B00"
    st.caption(combo_full_label(combo))
    try:
        st.plotly_chart(
            charts.build_distribution_overlay(percentiles, stats, combo),
            width="stretch",
            key="tab2-rq2-dist",
            config={"displayModeBar": False},
        )
        st.caption(
            "Share of candidates at each total score (1-point bins, base formula of the "
            "combination). Old-curriculum candidates (ct2006) are excluded in 2025."
        )
    except ValueError as error:
        st.caption(f"Distribution chart unavailable: {error}")


def render_method_notes(forecasts_res: data_loader.LoadResult) -> None:
    """Methods, full notebook conclusions, glossary and technical notes."""
    st.subheader("About UniPath Vietnam")
    forecasts = forecasts_res.data
    if not forecasts_res.error and isinstance(forecasts, pd.DataFrame):
        st.caption(
            f"Export coverage: {forecasts['program_id'].nunique()} programs, "
            f"{forecasts['university'].nunique()} universities, "
            f"{forecasts['field'].nunique()} fields."
        )
    else:
        st.caption("Export coverage is unavailable because forecast data could not be loaded.")
    st.markdown(about_content.PROJECT_OVERVIEW)
    st.markdown("### Full conclusions from the analysis notebooks")
    for title, text in about_content.CONCLUSIONS.items():
        with st.expander(title):
            st.markdown(text)
    st.markdown("### Glossary")
    st.dataframe(
        pd.DataFrame(
            list(about_content.GLOSSARY.items()), columns=["Term", "Meaning"]
        ),
        width="stretch",
        hide_index=True,
    )
    with st.container(key="technical-notes"):
        st.markdown("### Technical notes")
        st.markdown(about_content.TECHNICAL_NOTES)


@st.fragment
def render_results(
    results_res: data_loader.LoadResult,
    rq2_bundle: dict[str, data_loader.LoadResult],
    rq3_bundle: dict[str, data_loader.LoadResult],
    stability_res: data_loader.LoadResult | None = None,
    percentile_res: data_loader.LoadResult | None = None,
) -> None:
    """Results by research question, one sub-tab each."""
    results = _result_frame(results_res, "Evaluation results", _RESULT_COLUMNS)
    rq1, rq2, rq3 = st.tabs(
        ["RQ1: PM vs past cutoffs", "RQ2: The 2025 reform", "RQ3: Machine learning"]
    )
    with rq1:
        if results is not None:
            _render_rq1(results, stability_res)
    with rq2:
        _render_rq2(results, rq2_bundle, percentile_res)
    with rq3:
        if results is not None:
            _render_rq3(results, rq3_bundle)


# Older names kept for callers and tests.
render_tab2 = render_results
render_about = render_method_notes
