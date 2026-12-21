"""Streamlit UI for the overall-results, RQ2, and About views."""
from __future__ import annotations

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
    )


def _render_rq_conclusion(rows: pd.DataFrame, test_set: str) -> None:
    st.info(tab2_logic.build_rq_conclusion(rows, test_set=test_set))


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


def _render_f6(results: pd.DataFrame | None, rq3_bundle: dict[str, data_loader.LoadResult]) -> None:
    st.subheader("Evaluation summary")
    st.info(RQ1_RQ3_NO_COMPARE_NOTE)
    if results is None:
        return

    view = st.selectbox("Evaluation view", ("RQ1", "RQ3"), key="tab2_evaluation_view")
    if view == "RQ1":
        period = st.selectbox(
            "RQ1 test period", _RQ1_PERIODS, key="tab2_rq1_period"
        )
        methods = METHOD_ORDER[:3]
        test_set = "RQ1"
    else:
        period = "2024-2026"
        methods = METHOD_ORDER
        test_set = "RQ3"

    main_rows = _filtered_results(
        results, analysis="main", test_set=test_set, subset="all", period=period
    )
    if main_rows is None:
        return
    if main_rows.empty:
        st.info(f"No evaluation results for {view}, period {period}.")
        return

    if view == "RQ3":
        try:
            blocker = tab2_logic.check_rq3_equal_n(main_rows)
        except ValueError as error:
            st.error(f"RQ3 rendering blocked: {error}")
            return
        if blocker:
            st.error(blocker)
            return
        st.info(RIDGE_HYBRID_SENSITIVITY_NOTE)

    _render_rq_conclusion(main_rows, test_set)
    _render_metric_table(main_rows, methods, f"{view} {period}")

    main_diff_rows = _filtered_results(
        results, analysis="main", test_set=test_set, subset="all", period=period
    )
    sensitivity_rows = _filtered_results(
        results,
        analysis="sensitivity",
        test_set=test_set,
        subset="cluster_university",
        period=period,
    )
    if main_diff_rows is None or sensitivity_rows is None:
        return
    main_ci = main_diff_rows.loc[
        main_diff_rows["metric"].eq("diff_MAE") & main_diff_rows["ci_lo"].notna()
    ]
    sensitivity_ci = sensitivity_rows.loc[
        sensitivity_rows["metric"].eq("diff_MAE") & sensitivity_rows["ci_lo"].notna()
    ]
    if main_ci.empty and sensitivity_ci.empty:
        st.info(f"No confidence intervals available for {view}, period {period}.")
    else:
        try:
            st.plotly_chart(
                charts.build_forest_plot(main_ci, sensitivity_ci),
                width="stretch",
            )
        except ValueError as error:
            st.error(f"{view} confidence intervals: {error}")

    with st.expander("Robustness checks"):
        for subset, title in (
            ("drop_flag_cert2", "Exclude certificate-bonus rows (flag_cert = 2)"),
            ("drop_composite2026", "Exclude 2026 composite-score rows"),
        ):
            st.markdown(f"**{title}**")
            rows = _filtered_results(
                results,
                analysis="robustness",
                test_set=test_set,
                subset=subset,
                period=period,
            )
            if rows is not None:
                _render_metric_table(rows, methods, title)

    for subset, title in (
        ("flag_cert0", "No certificate points (flag_cert = 0)"),
        ("flag_cert1", "Certificate replaces English (flag_cert = 1)"),
        ("flag_cert2", "Certificate bonus points (flag_cert = 2)"),
        ("formula_change1", "Formula changes"),
    ):
        with st.expander(f"Descriptive subgroup: {title}"):
            rows = _filtered_results(
                results,
                analysis="descriptive",
                test_set=test_set,
                subset=subset,
                period=period,
            )
            if rows is not None:
                _render_metric_table(rows, methods, title)

    with st.expander("By field — Descriptive only"):
        st.caption("Descriptive only; these subgroup results are not confirmatory.")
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
            st.info(f"No by-field results for {view}, period {period}.")

    if view == "RQ3":
        with st.expander("RQ3 summary and model coefficients"):
            summary = _bundle_frame(
                rq3_bundle, "summary", "RQ3 summary", _RQ3_COLUMNS["summary"]
            )
            if summary is not None:
                if summary.empty:
                    st.info("No rows available in rq3_summary.csv.")
                else:
                    summary_display = summary.copy()
                    if "method" in summary_display:
                        summary_display["method"] = summary_display["method"].map(method_label)
                    if "metric" in summary_display:
                        summary_display["metric"] = summary_display["metric"].replace(
                            METRIC_LABELS
                        )
                    st.dataframe(
                        summary_display.rename(columns={"method": "Method", "metric": "Metric"}),
                        width="stretch",
                        hide_index=True,
                    )
            coefficients = _bundle_frame(
                rq3_bundle,
                "coef_importance",
                "RQ3 coefficient importance",
                _RQ3_COLUMNS["coef_importance"],
            )
            if coefficients is not None:
                if coefficients.empty:
                    st.info("No rows available in rq3_coef_importance.csv.")
                else:
                    st.dataframe(
                        coefficients.rename_axis("feature").reset_index(),
                        width="stretch",
                        hide_index=True,
                    )


def _render_f7(results: pd.DataFrame | None, rq2_bundle: dict[str, data_loader.LoadResult]) -> None:
    st.subheader("RQ2: Error by year and combination")
    mae_by_year = _bundle_frame(
        rq2_bundle, "mae_by_year", "RQ2 MAE by year", _RQ2_COLUMNS["mae_by_year"]
    )
    if mae_by_year is not None:
        if mae_by_year.empty:
            st.info("No rows available for RQ2 MAE by year.")
        else:
            try:
                lines = tab2_logic.rq2_mae_lines(
                    mae_by_year, results, include_ml=results is not None
                )
                differences = tab2_logic.rq2_mae_diff(mae_by_year)
                if lines.empty:
                    st.info("No yearly RQ2 MAE estimates are available.")
                else:
                    _render_highest_mae(
                        mae_by_year,
                        group_columns=("year",),
                        label="Highest yearly MAE",
                    )
                    st.plotly_chart(
                        charts.build_rq2_mae_chart(lines, differences),
                        width="stretch",
                    )
            except ValueError as error:
                st.error(f"RQ2 MAE by year: {error}")

    combo_df = _bundle_frame(
        rq2_bundle, "by_combo", "RQ2 by combination", _RQ2_COLUMNS["by_combo"]
    )
    regression_df = _bundle_frame(
        rq2_bundle, "regression", "RQ2 regression", _RQ2_COLUMNS["regression"]
    )
    rows_df = _bundle_frame(
        rq2_bundle, "rows", "RQ2 row-level data", _RQ2_COLUMNS["rows"]
    )
    if combo_df is not None and regression_df is not None:
        if combo_df.empty:
            st.info("No combination-level RQ2 rows are available.")
        elif regression_df.empty:
            st.info("No RQ2 regression rows are available.")
        else:
            show_rows = st.checkbox(
                "Overlay row-level points from rq2_rows.csv",
                value=False,
                disabled=rows_df is None,
                key="tab2_rq2_show_rows",
            )
            try:
                slopes = tab2_logic.rq2_slopes(regression_df)
                figure = charts.build_rq2_combo_scatter(
                    combo_df, slopes, rows_df, show_rows=show_rows
                )
                st.plotly_chart(figure, width="stretch", key="tab2-rq2-scatter")
                _render_highest_mae(
                    combo_df,
                    group_columns=("year", "combo_group"),
                    label="Highest combination MAE",
                )
            except ValueError as error:
                st.error(f"RQ2 combination scatter: {error}")
    st.info(RQ2_2025_NOTE)
    st.info(RQ2_B00_NOTE)

    with st.expander("Candidate counts and mean scores by combination"):
        stats = _bundle_frame(
            rq2_bundle, "combo_stats", "RQ2 combination statistics",
            _RQ2_COLUMNS["combo_stats"],
        )
        if stats is not None:
            if stats.empty:
                st.info("No rows available for RQ2 combination statistics.")
            else:
                try:
                    st.plotly_chart(
                        charts.build_rq2_combo_stats_chart(stats),
                        width="stretch",
                    )
                except ValueError as error:
                    st.error(f"RQ2 combination statistics: {error}")


def render_about(forecasts_res: data_loader.LoadResult) -> None:
    st.subheader("About UniPath Vietnam")
    forecasts = forecasts_res.data
    if not forecasts_res.error and isinstance(forecasts, pd.DataFrame):
        st.caption(
            f"Export coverage: {forecasts['program_id'].nunique()} programs · "
            f"{forecasts['university'].nunique()} universities · "
            f"{forecasts['field'].nunique()} fields"
        )
    else:
        st.caption("Export coverage is unavailable because forecast data could not be loaded.")
    st.markdown(about_content.PROJECT_OVERVIEW)
    st.markdown("### Notebook conclusions (7a–7c)")
    for title, text in about_content.CONCLUSIONS.items():
        with st.expander(title):
            st.markdown(text)
    st.markdown("### Glossary")
    for term, meaning in about_content.GLOSSARY.items():
        st.markdown(f"**{term}** — {meaning}")
    with st.container(key="technical-notes"):
        st.subheader("Technical notes")
        st.markdown(about_content.TECHNICAL_NOTES)


@st.fragment
def render_tab2(
    results_res: data_loader.LoadResult,
    rq2_bundle: dict[str, data_loader.LoadResult],
    rq3_bundle: dict[str, data_loader.LoadResult],
) -> None:
    """Render the evaluation summary, RQ2 charts, and static project information."""
    with st.spinner("Loading overall results..."):
        results = _result_frame(results_res, "Evaluation results", _RESULT_COLUMNS)
        _render_f6(results, rq3_bundle)
        _render_f7(results, rq2_bundle)
