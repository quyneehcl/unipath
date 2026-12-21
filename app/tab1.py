"""Streamlit UI for the Tab 1 program explorer."""
from __future__ import annotations

import pandas as pd
import streamlit as st

try:
    from app import charts, data_loader, row_warnings, tab1_logic
    from app.ui_constants import (
        F2_FOOTNOTE, SCALE_FORMULA_NOTE, combo_full_label, format_number,
        method_label,
    )
except ModuleNotFoundError:  # when app/ is on sys.path
    import charts
    import data_loader
    import row_warnings
    import tab1_logic
    from ui_constants import (
        F2_FOOTNOTE, SCALE_FORMULA_NOTE, combo_full_label, format_number,
        method_label,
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

    # Short codes keep the metric from being cut off ("Ridge regre...").
    scale_text = f" ({summary['scale']}-point scale)" if summary["scale"] is not None else ""
    kpis = st.columns(3)
    with kpis[0]:
        st.metric(f"Actual cutoff{scale_text}", format_number(summary["cutoff"]),
                  help="The cutoff the university published for this year.")
    with kpis[1]:
        st.metric(
            f"PM forecast{scale_text}", format_number(pm["forecast"]) if pm_ok else "N/A",
            help="Score at last year's percentile in this year's score distribution.",
        )
    with kpis[2]:
        st.metric(
            "PM error (30-point scale)", format_number(pm["err_30"]) if pm_ok else "N/A",
            help="Forecast minus actual, converted to a 30-point scale. Negative means too low.",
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
) -> None:
    percentiles = _dataframe(percentile_res, "Percentile tables")
    if percentiles is None:
        return
    st.subheader("How PM got this forecast")
    pm_row = data_loader.pm_row(forecasts, selected_year, selected_program, selected_combo)
    if pm_row is None:
        st.caption("No percentile-mapping forecast is available for this selection.")
        return
    explanation = tab1_logic.build_pm_explanation(pm_row)
    st.markdown(str(explanation["template"]))
    special_cases = explanation["special_cases"]
    if isinstance(special_cases, list) and special_cases:
        st.caption(" ".join(special_cases))
    try:
        st.plotly_chart(charts.build_pm_story_chart(pm_row, percentiles),
                        width="stretch", config={"displayModeBar": False}, key="tab1-pm")
    except ValueError as error:
        st.caption(f"Chart unavailable: {error}")


def _render_history(
    forecasts: pd.DataFrame, cutoffs_res: data_loader.LoadResult,
    selected_program: str, selected_combo: str, selected_year: int,
) -> None:
    cutoffs = _dataframe(cutoffs_res, "Cutoff history")
    if cutoffs is None:
        return
    with st.expander("Cutoff history, 2021–2026"):
        try:
            history_chart, needs_note = charts.build_cutoff_history_chart(
                cutoffs, forecasts, program_id=selected_program, combo=selected_combo,
            )
            history_chart.update_layout(legend={"orientation": "h", "y": -0.2, "x": 0,
                                                "title_text": ""})
            st.plotly_chart(history_chart, width="stretch", config={"displayModeBar": False},
                            key="tab1-history")
            notes = ["Click a method in the legend to show or hide it."]
            if needs_note:
                notes.append(SCALE_FORMULA_NOTE)
            st.caption(" ".join(notes))
            history = data_loader.actual_history(cutoffs, selected_program, selected_combo)
            source = history.loc[history["year"] == selected_year, "source_url"]
            if not source.empty and pd.notna(source.iloc[0]) and str(source.iloc[0]).strip():
                st.markdown(f"[Source for the {selected_year} cutoff]({source.iloc[0]})")
            else:
                st.caption("Source link unavailable")
        except data_loader.DataError as error:
            st.error(str(error))


def _render_detail_sections(
    row_df: pd.DataFrame, summary: tab1_logic.RowSummary,
    display: pd.DataFrame, scale: int | None,
) -> None:
    st.subheader("How every method did")
    try:
        st.plotly_chart(charts.build_methods_dot_chart(row_df), width="stretch",
                        config={"displayModeBar": False}, key="tab1-methods")
    except ValueError as error:
        st.caption(f"Chart unavailable: {error}")
    closest = ", ".join(summary["closest_methods"]) or "none"
    st.caption(
        f"Numbers are each method's miss in points. Closest on this row: {closest}; "
        "one row says little about which method is best overall."
    )
    with st.expander("Table of all five methods"):
        if scale is not None:
            st.caption(f"Forecast and actual are on the original {scale}-point scale.")
        st.dataframe(display, width="stretch", hide_index=True)
        st.caption(
            "★ indicates the closest method in hindsight, this row only—not the best method "
            "overall. " + F2_FOOTNOTE
        )


def _combination_note(cutoffs: pd.DataFrame | None, program_id: str, year: int,
                      combo: str, combos: list[dict]) -> str:
    """Which combinations the cutoff applies to, from the cutoff sheet's `combos` column."""
    parts: list[str] = []
    if cutoffs is not None and {"program_id", "year", "combos", "combo_main"} <= set(cutoffs.columns):
        rows = cutoffs.loc[
            cutoffs["program_id"].eq(program_id)
            & (pd.to_numeric(cutoffs["year"], errors="coerce") == year)
            & cutoffs["combo_main"].eq(combo)
        ]
        if not rows.empty:
            listed = [c for c in str(rows.iloc[0]["combos"]).split("|") if c and c != combo]
            if listed:
                parts.append(", ".join(listed) + " share the same cutoff")
    others = [item["combo"] for item in combos if item["combo"] != combo]
    if others:
        parts.append(
            ", ".join(others) + (" also has" if len(others) == 1 else " also have")
            + " a separate cutoff this year"
        )
    note = f"Forecast for **{combo_full_label(combo)}**"
    note += ("; " + "; ".join(parts) + "." if parts else ".")
    selected = next((item for item in combos if item["combo"] == combo), None)
    if selected is not None and selected.get("is_main") != 1:
        note += (" This is an alternate combination: the school derives its cutoff from the "
                 "main one by an offset, so it is left out of the overall results.")
    return note


@st.fragment
def render_tab1(
    forecasts_res: data_loader.LoadResult,
    cutoffs_res: data_loader.LoadResult,
    percentile_res: data_loader.LoadResult,
) -> None:
    st.caption(
        "Pick a program to see how each method would have forecast its cutoff, "
        "and how far off each one was."
    )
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

    selectors = st.columns([1.2, 1.2, 0.7, 1.1])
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
    with selectors[2]:
        st.selectbox(
            "Admission year",
            options["years"],
            key="tab1_year",
            on_change=_write_filter_query_params,
        )
    combo_labels = {item["combo"]: item["label"] for item in options["combos"]}
    selected_combo = str(options["combo"])
    selected_combo_option = next(
        item for item in options["combos"] if item["combo"] == selected_combo
    )
    with selectors[3]:
        if len(combo_labels) > 1:
            st.selectbox(
                "Combination",
                list(combo_labels),
                format_func=lambda combo: combo_labels[combo],
                help=(
                    "This program set a separate cutoff for these combinations this year. "
                    "Alternate combinations are derived from the main one by an offset, so "
                    "they are left out of the overall results."
                ),
                key="tab1_combo",
                on_change=_write_filter_query_params,
            )
    cutoffs_frame = cutoffs_res.data if isinstance(cutoffs_res.data, pd.DataFrame) else None
    st.markdown(_combination_note(
        cutoffs_frame, str(options["program_id"]), int(options["year"]),
        selected_combo, options["combos"],
    ))
    st.button("Reset filters", key="tab1_reset_filters", on_click=_reset_filters,
              type="tertiary")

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
    _render_chart_sections(
        forecasts,
        cutoffs_res,
        percentile_res,
        selected_program,
        selected_combo,
        selected_year,
    )
    _render_detail_sections(row_df, summary, display, scale)
    _render_history(forecasts, cutoffs_res, selected_program, selected_combo, selected_year)
