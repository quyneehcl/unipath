"""Streamlit UI for the Tab 1 program explorer."""
from __future__ import annotations

import pandas as pd
import streamlit as st

try:
    from app import charts, data_loader, row_warnings, tab1_logic
    from app.ui_constants import (
        COMBO_HELP, F2_FOOTNOTE, SCALE_FORMULA_NOTE, format_number, method_label,
    )
except ModuleNotFoundError:  # when app/ is on sys.path
    import charts
    import data_loader
    import row_warnings
    import tab1_logic
    from ui_constants import (
        COMBO_HELP, F2_FOOTNOTE, SCALE_FORMULA_NOTE, format_number, method_label,
    )

CHART_CONFIG = {"modeBarButtonsToRemove": ["select2d", "lasso2d"]}
FILTER_QUERY_KEYS = ("university", "program_id", "combo", "year")


def _dataframe(result: data_loader.LoadResult, label: str) -> pd.DataFrame | None:
    if result.error:
        st.error(f"{label}: {result.error}")
        return None
    if not isinstance(result.data, pd.DataFrame):
        st.error(f"{label}: no data returned.")
        return None
    return result.data


def _initialize_filter_state(forecasts: pd.DataFrame) -> str | None:
    keys = ("tab1_university", "tab1_program_id", "tab1_combo", "tab1_year")
    if any(key in st.session_state for key in keys):
        return None
    try:
        options = tab1_logic.initial_filter_options(
            forecasts, st.query_params.to_dict()
        )
    except ValueError as error:
        return str(error)
    st.session_state["tab1_university"] = options["university"]
    st.session_state["tab1_program_id"] = options["program_id"]
    st.session_state["tab1_combo"] = options["combo"]
    st.session_state["tab1_year"] = options["year"]
    return None


def _write_filter_query_params() -> None:
    for key in FILTER_QUERY_KEYS:
        value = st.session_state.get(f"tab1_{key}")
        if value is not None:
            st.query_params[key] = str(value)


def _reset_filters() -> None:
    for key in ("tab1_university", "tab1_program_id", "tab1_combo", "tab1_year"):
        st.session_state.pop(key, None)
    st.query_params.clear()


def _render_summary_kpis(
    summary: tab1_logic.RowSummary, combo_label_text: str
) -> None:
    st.caption(
        f"{summary['university']} · {summary['program_name']} · "
        f"{combo_label_text} · {summary['year']}"
    )
    pm = next(
        (method for method in summary["methods"] if method["method"] == "PM"), None
    )
    pm_ok = pm is not None and pm["available"] and pm["err_30"] is not None
    if pm_ok:
        error = float(pm["err_30"])
        band = "within ±0.5" if pm["within05"] else "outside ±0.5"
        if error == 0:
            headline = (
                f"PM forecast {format_number(pm['forecast'])} matches the actual cutoff "
                f"{format_number(summary['cutoff'])}."
            )
        else:
            direction = "too high" if error > 0 else "too low"
            headline = (
                f"PM forecast {format_number(pm['forecast'])} vs actual cutoff "
                f"{format_number(summary['cutoff'])}: {format_number(abs(error))} points "
                f"{direction} on the 30-point scale ({band})."
            )
    else:
        headline = "No percentile-mapping forecast is available for this row."
    st.markdown(f"**{headline}**")

    closest_labels = [method_label(method) for method in summary["closest_methods"]]
    scale_text = f" ({summary['scale']}-point scale)" if summary["scale"] is not None else ""
    kpis = st.columns(4)
    with kpis[0]:
        st.metric(f"Actual cutoff{scale_text}", format_number(summary["cutoff"]))
    with kpis[1]:
        st.metric(
            f"PM forecast{scale_text}", format_number(pm["forecast"]) if pm_ok else "N/A"
        )
    with kpis[2]:
        st.metric(
            "PM error (30-point scale)", format_number(pm["err_30"]) if pm_ok else "N/A"
        )
    with kpis[3]:
        st.metric(
            "Closest in hindsight",
            ", ".join(closest_labels) if closest_labels else "N/A",
            help=(
                "Method with the smallest error on this row only, known after the cutoff "
                "was published. It is not the best method overall."
            ),
        )


def _build_method_display(row_df: pd.DataFrame, year: int) -> tuple[pd.DataFrame, int | None]:
    table, best_methods, scale = tab1_logic.format_forecast_table(row_df, year=year)
    display = table.copy()
    display["method"] = display["method"].map(
        lambda method: (
            f"{method_label(method)} ★ Closest on this row"
            if method in best_methods else method_label(method)
        )
    )
    display = display.rename(columns={
        "method": "Method",
        "forecast": "Forecast (original scale)",
        "actual": "Actual (original scale)",
        "err_30": "Error (30-point scale)",
        "within05": "Within ±0.5",
        "na_reason": "Availability reason",
    })
    if not display["Forecast (original scale)"].eq("N/A").any():
        display = display.drop(columns=["Availability reason"])
    return display, scale


def _render_chart_sections(
    forecasts: pd.DataFrame,
    cutoffs_res: data_loader.LoadResult,
    percentile_res: data_loader.LoadResult,
    selected_program: str,
    selected_combo: str,
    selected_year: int,
) -> tuple[dict[str, str | list[str]] | None, str]:
    cutoffs = _dataframe(cutoffs_res, "Cutoff history")
    if cutoffs is not None:
        st.subheader("Cutoff history")
        try:
            history_chart, needs_note = charts.build_cutoff_history_chart(
                cutoffs,
                forecasts,
                program_id=selected_program,
                combo=selected_combo,
            )
            st.plotly_chart(history_chart, width="stretch", config=CHART_CONFIG)
            if needs_note:
                st.info(SCALE_FORMULA_NOTE)
            history = data_loader.actual_history(cutoffs, selected_program, selected_combo)
            source = history.loc[history["year"] == selected_year, "source_url"]
            if not source.empty and pd.notna(source.iloc[0]) and str(source.iloc[0]).strip():
                st.markdown(f"[Source for {selected_year}]({source.iloc[0]})")
            else:
                st.caption("Source link unavailable")
        except data_loader.DataError as error:
            st.error(str(error))

    percentiles = _dataframe(percentile_res, "Percentile tables")
    explanation = None
    explanation_reason = "Percentile data is unavailable for this selection."
    if percentiles is not None:
        st.subheader("Percentile mapping")
        pm_row = data_loader.pm_row(forecasts, selected_year, selected_program, selected_combo)
        if pm_row is None:
            explanation_reason = "No PM forecast is available for this selection."
            st.info(explanation_reason)
        else:
            figures, error, off_curve = charts.build_pm_mapping_chart(pm_row, percentiles)
            if error:
                st.error(error)
            elif figures is not None:
                for column, figure in zip(st.columns(2), figures):
                    with column:
                        figure.update_layout(height=340)
                        st.plotly_chart(
                            figure, width="stretch", config=CHART_CONFIG
                        )
            explanation = tab1_logic.build_pm_explanation(pm_row)
            if off_curve:
                st.warning(
                    "The PM forecast is off the percentile curve by more than the rounding tolerance."
                )
    return explanation, explanation_reason


def _render_detail_sections(
    display: pd.DataFrame,
    scale: int | None,
    pm_explanation: dict[str, str | list[str]] | None,
    pm_explanation_reason: str,
) -> None:
    with st.expander("All five methods"):
        if scale is not None:
            st.caption(f"Original score scale: {scale}")
        st.dataframe(display, width="stretch", hide_index=True)
        st.caption(
            "★ indicates the closest method in hindsight, this row only—not the best method overall."
        )
        st.caption(F2_FOOTNOTE)
    with st.expander("How percentile mapping got this number"):
        if pm_explanation is None:
            st.info(pm_explanation_reason)
        else:
            st.markdown(str(pm_explanation["template"]))
            special_cases = pm_explanation["special_cases"]
            if isinstance(special_cases, list):
                for note in special_cases:
                    st.info(note)


@st.fragment
def render_tab1(
    forecasts_res: data_loader.LoadResult,
    cutoffs_res: data_loader.LoadResult,
    percentile_res: data_loader.LoadResult,
) -> None:
    st.subheader("Program explorer")
    forecasts = _dataframe(forecasts_res, "Forecasts")
    if forecasts is None:
        _dataframe(cutoffs_res, "Cutoff history")
        _dataframe(percentile_res, "Percentile tables")
        return

    default_error = _initialize_filter_state(forecasts)
    had_filter_query = any(key in st.query_params for key in FILTER_QUERY_KEYS)
    if default_error:
        st.info(f"{default_error}. Choose a program manually.")
    options = tab1_logic.get_filter_options(
        forecasts,
        university=st.session_state.get("tab1_university"),
        program_id=st.session_state.get("tab1_program_id"),
        combo=st.session_state.get("tab1_combo"),
        year=st.session_state.get("tab1_year"),
    )
    for key in ("university", "program_id", "combo", "year"):
        st.session_state[f"tab1_{key}"] = options[key]

    if options["empty"]:
        st.info("No matching programs")
        return

    st.button("Reset filters", key="tab1_reset_filters", on_click=_reset_filters)
    selectors = st.columns(4)
    with selectors[0]:
        st.selectbox(
            "University",
            options["universities"],
            key="tab1_university",
            on_change=_write_filter_query_params,
        )
    program_names = {item["program_id"]: item["program_name"] for item in options["programs"]}
    with selectors[1]:
        st.selectbox(
            "Program",
            list(program_names),
            format_func=lambda program: program_names[program],
            key="tab1_program_id",
            on_change=_write_filter_query_params,
        )
    combo_labels = {item["combo"]: item["label"] for item in options["combos"]}
    selected_combo = str(options["combo"])
    selected_combo_option = next(
        item for item in options["combos"] if item["combo"] == selected_combo
    )
    combo_help = COMBO_HELP.get(
        selected_combo, "Subject-group details are unavailable for this code."
    )
    if selected_combo_option["is_main"] != 1:
        combo_help += " This is an alternate combination for this program."
    with selectors[2]:
        st.selectbox(
            "Combination",
            list(combo_labels),
            format_func=lambda combo: combo_labels[combo],
            help=combo_help,
            key="tab1_combo",
            on_change=_write_filter_query_params,
        )
    with selectors[3]:
        st.selectbox(
            "Admission year",
            options["years"],
            key="tab1_year",
            on_change=_write_filter_query_params,
        )

    selected_year = int(st.session_state["tab1_year"])
    selected_program = str(st.session_state["tab1_program_id"])
    selected_combo = str(st.session_state["tab1_combo"])
    if had_filter_query:
        _write_filter_query_params()
    row_df = data_loader.row_forecasts(
        forecasts,
        year=selected_year,
        program_id=selected_program,
        combo=selected_combo,
    )

    summary = tab1_logic.build_row_summary(row_df)
    _render_summary_kpis(summary, selected_combo_option["label"])

    warnings = row_warnings.build_warnings(row_df)
    if warnings:
        sections = []
        for section in ("Why this row is different", "Note"):
            items = [warning.text for warning in warnings if warning.section == section]
            if items:
                bullets = "\n".join(f"- {text}" for text in items)
                sections.append(f"**{section}**\n\n{bullets}")
        with st.container(key="row-heads-up"):
            st.info("\n\n".join(sections), icon="ℹ️")

    display, scale = _build_method_display(row_df, year=selected_year)
    pm_explanation, pm_explanation_reason = _render_chart_sections(
        forecasts,
        cutoffs_res,
        percentile_res,
        selected_program,
        selected_combo,
        selected_year,
    )
    _render_detail_sections(display, scale, pm_explanation, pm_explanation_reason)
