"""Streamlit UI for the Tab 1 program explorer."""
from __future__ import annotations

import pandas as pd
import streamlit as st

try:
    from app import charts, data_loader, row_warnings, tab1_logic
    from app.ui_constants import COMBO_HELP, F2_FOOTNOTE, SCALE_FORMULA_NOTE, method_label
except ModuleNotFoundError:  # when app/ is on sys.path
    import charts
    import data_loader
    import row_warnings
    import tab1_logic
    from ui_constants import COMBO_HELP, F2_FOOTNOTE, SCALE_FORMULA_NOTE, method_label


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
        university, program_id, combo, year = tab1_logic.pick_default_selection(forecasts)
    except ValueError as error:
        return str(error)
    st.session_state["tab1_university"] = university
    st.session_state["tab1_program_id"] = program_id
    st.session_state["tab1_combo"] = combo
    st.session_state["tab1_year"] = year
    return None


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

    selectors = st.columns(4)
    with selectors[0]:
        st.selectbox("University", options["universities"], key="tab1_university")
    program_names = {item["program_id"]: item["program_name"] for item in options["programs"]}
    with selectors[1]:
        st.selectbox(
            "Program",
            list(program_names),
            format_func=lambda program: program_names[program],
            key="tab1_program_id",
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
        )
    with selectors[3]:
        st.selectbox("Admission year", options["years"], key="tab1_year")

    selected_year = int(st.session_state["tab1_year"])
    selected_program = str(st.session_state["tab1_program_id"])
    selected_combo = str(st.session_state["tab1_combo"])
    row_df = data_loader.row_forecasts(
        forecasts,
        year=selected_year,
        program_id=selected_program,
        combo=selected_combo,
    )

    st.subheader("Forecast methods")
    for warning in row_warnings.build_warnings(row_df):
        st.warning(warning.text)
    table, best_methods, scale = tab1_logic.format_forecast_table(row_df, year=selected_year)
    display = table.copy()
    display["method"] = display["method"].map(
        lambda method: (
            f"{method_label(method)} ★ Best on row"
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
    if scale is not None:
        st.caption(f"Original score scale: {scale}")
    st.dataframe(display, width="stretch", hide_index=True)
    st.caption(F2_FOOTNOTE)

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
            st.plotly_chart(history_chart, width="stretch")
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
    if percentiles is not None:
        st.subheader("Percentile mapping")
        pm_row = data_loader.pm_row(forecasts, selected_year, selected_program, selected_combo)
        if pm_row is None:
            st.info("No PM forecast is available for this selection.")
            return
        chart, error, off_curve = charts.build_pm_mapping_chart(pm_row, percentiles)
        if error:
            st.error(error)
        elif chart is not None:
            chart.update_layout(height=340, margin={"l": 24, "r": 16, "t": 56, "b": 36})
            st.plotly_chart(chart, width="stretch")
        explanation = tab1_logic.build_pm_explanation(pm_row)
        st.markdown(str(explanation["template"]))
        special_cases = explanation["special_cases"]
        if isinstance(special_cases, list):
            for note in special_cases:
                st.info(note)
        if off_curve:
            st.warning(
                "The PM forecast is off the percentile curve by more than the rounding tolerance."
            )
