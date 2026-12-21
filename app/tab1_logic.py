"""Pure filter and forecast-table logic for the Tab 1 program explorer."""
from __future__ import annotations

from collections.abc import Mapping
from typing import TypedDict

import numpy as np
import pandas as pd

try:
    from app.data_loader import TIE_TOL, na_reason
    from app.ui_constants import METHOD_ORDER, combo_full_label, format_number
except ModuleNotFoundError:  # when app/ is on sys.path
    from data_loader import TIE_TOL, na_reason
    from ui_constants import METHOD_ORDER, combo_full_label, format_number

_METHOD_SET = set(METHOD_ORDER)
_ML_METHODS = {"Ridge", "Hybrid"}


class MethodSummary(TypedDict):
    method: str
    available: bool
    forecast: float | None
    err_30: float | None
    abs_err_30: float | None
    within05: bool | None
    na_reason: str


class RowSummary(TypedDict):
    university: str
    program_id: str
    program_name: str
    combo: str
    year: int
    scale: int | None
    cutoff: float | None
    methods: list[MethodSummary]
    closest_methods: list[str]


def _keep_or_first(options: list, previous):
    if previous in options:
        return previous
    return options[0] if options else None


def get_filter_options(
    forecasts_df: pd.DataFrame,
    *,
    university: str | None,
    program_id: str | None,
    combo: str | None,
    year: int | None,
) -> dict[str, object]:
    """Return cascading F1 options and the preserved-or-first valid selections."""
    required = {"university", "program_id", "program_name", "combo", "is_main", "year"}
    missing = sorted(required - set(forecasts_df.columns))
    if missing:
        raise ValueError(f"forecasts_df is missing filter column(s): {', '.join(missing)}")

    valid = forecasts_df.dropna(subset=list(required))
    universities = sorted(valid["university"].unique().tolist())
    selected_university = _keep_or_first(universities, university)

    by_university = valid.loc[valid["university"] == selected_university]
    programs_df = (
        by_university.loc[:, ["program_id", "program_name"]]
        .drop_duplicates("program_id")
        .sort_values(["program_name", "program_id"], kind="stable")
    )
    programs = programs_df.to_dict("records")
    program_ids = [item["program_id"] for item in programs]
    selected_program = _keep_or_first(program_ids, program_id)

    by_program = by_university.loc[by_university["program_id"] == selected_program]
    # Year comes before combination: most programs have one forecast combination, and the
    # alternate ones exist only in a single year, so the combination list depends on the year.
    year_values = sorted(
        int(value) for value in pd.to_numeric(by_program["year"], errors="coerce").dropna().unique()
    )
    selected_year = _keep_or_first(year_values, year)
    by_year = by_program.loc[pd.to_numeric(by_program["year"], errors="coerce") == selected_year]
    combos_df = (
        by_year.groupby("combo", as_index=False)["is_main"]
        .max()
        .sort_values(["is_main", "combo"], ascending=[False, True], kind="stable")
    )
    combos = [
        {
            "combo": row.combo,
            "is_main": int(row.is_main),
            "label": combo_full_label(row.combo)
            + (" (alternate)" if row.is_main != 1 else ""),
        }
        for row in combos_df.itertuples(index=False)
    ]
    combo_values = [item["combo"] for item in combos]
    selected_combo = _keep_or_first(combo_values, combo)
    matches = by_year.loc[by_year["combo"] == selected_combo]

    return {
        "universities": universities,
        "university": selected_university,
        "programs": programs,
        "program_id": selected_program,
        "combos": combos,
        "combo": selected_combo,
        "years": year_values,
        "year": selected_year,
        "empty": matches.empty,
    }


def pick_default_selection(forecasts_df: pd.DataFrame) -> tuple[str, str, str, int]:
    """Pick a recent main row with all five methods' original and 30-point forecasts."""
    required = {
        "university", "program_id", "program_name", "combo", "year", "is_main", "method",
        "pred", "pred_30",
    }
    missing = sorted(required - set(forecasts_df.columns))
    if missing:
        raise ValueError(f"forecasts_df is missing selection column(s): {', '.join(missing)}")

    candidates = forecasts_df.assign(
        _numeric_year=pd.to_numeric(forecasts_df["year"], errors="coerce")
    )
    candidates = candidates.loc[
        candidates["is_main"].eq(1) & candidates["_numeric_year"].between(2024, 2026)
    ]
    keys = ["university", "program_id", "combo", "_numeric_year"]
    complete = candidates.groupby(keys, dropna=False).filter(
        lambda rows: set(rows.loc[
            rows["method"].isin(_METHOD_SET)
            & rows["pred"].notna()
            & rows["pred_30"].notna(),
            "method",
        ]) == _METHOD_SET
    )
    if complete.empty:
        raise ValueError("No complete main forecast row is available for 2024–2026")

    row = complete.sort_values(
        ["_numeric_year", "university", "program_name", "program_id", "combo"],
        ascending=[False, True, True, True, True],
        kind="stable",
    ).iloc[0]
    return str(row["university"]), str(row["program_id"]), str(row["combo"]), int(
        row["_numeric_year"]
    )


def initial_filter_options(
    forecasts_df: pd.DataFrame,
    query_params: Mapping[str, object],
) -> dict[str, object]:
    """Resolve a shareable filter selection, falling back to the app default if invalid."""
    defaults = pick_default_selection(forecasts_df)
    year_value = query_params.get("year", defaults[3])
    try:
        requested_year = int(year_value)
    except (TypeError, ValueError):
        requested_year = defaults[3]

    requested = {
        "university": query_params.get("university", defaults[0]),
        "program_id": query_params.get("program_id", defaults[1]),
        "combo": query_params.get("combo", defaults[2]),
        "year": requested_year,
    }
    options = get_filter_options(forecasts_df, **requested)
    for key in ("university", "program_id", "combo"):
        if key in query_params and str(options[key]) != str(query_params[key]):
            return get_filter_options(
                forecasts_df,
                university=defaults[0],
                program_id=defaults[1],
                combo=defaults[2],
                year=defaults[3],
            )
    if "year" in query_params and options["year"] != requested_year:
        return get_filter_options(
            forecasts_df,
            university=defaults[0],
            program_id=defaults[1],
            combo=defaults[2],
            year=defaults[3],
        )
    return options


def find_best_methods(row_df: pd.DataFrame) -> set[str]:
    """Return every displayed method tied for the smallest unrounded absolute error."""
    required = {"method", "abs_err_30"}
    if row_df.empty or not required.issubset(row_df.columns):
        return set()

    errors = pd.to_numeric(row_df["abs_err_30"], errors="coerce")
    valid = row_df["method"].isin(_METHOD_SET) & errors.notna() & np.isfinite(errors)
    if not valid.any():
        return set()
    minimum = errors.loc[valid].min()
    return set(row_df.loc[valid & (errors - minimum).abs().le(TIE_TOL), "method"].astype(str))


def _format_score(value: object) -> str:
    if pd.isna(value):
        return "N/A"
    return format_number(float(value))


def _format_within(value: object) -> str:
    if pd.isna(value):
        return "N/A"
    return "Yes" if bool(value) else "No"


def _number_or_none(value: object) -> float | None:
    return None if pd.isna(value) else float(value)


def build_row_summary(row_df: pd.DataFrame) -> RowSummary:
    """Build a UI-ready contract from one selected forecast row without deriving metrics."""
    required = {
        "university", "program_id", "program_name", "combo", "year", "is_main", "method",
        "pred", "cutoff", "scale", "err_30", "abs_err_30", "within05",
    }
    missing = sorted(required - set(row_df.columns))
    if missing:
        raise ValueError(f"row_df is missing summary column(s): {', '.join(missing)}")
    if row_df.empty:
        raise ValueError("row_df must contain at least one forecast row")
    if row_df["method"].duplicated().any():
        raise ValueError("row_df contains duplicate forecast methods")

    first = row_df.iloc[0]
    year = int(first["year"])
    main_values = row_df["is_main"].dropna()
    is_main = int(main_values.iloc[0]) if not main_values.empty else None
    non_main_early = year in (2023, 2024) and is_main == 0
    by_method = row_df.set_index("method", drop=False)
    methods: list[MethodSummary] = []
    available_methods = []

    for method in METHOD_ORDER:
        row = by_method.loc[method] if method in by_method.index else None
        available = (
            not non_main_early
            and row is not None
            and pd.notna(row["pred"])
        )
        reason = "" if available else na_reason(method, year, is_main)
        methods.append({
            "method": method,
            "available": bool(available),
            "forecast": _number_or_none(row["pred"]) if available else None,
            "err_30": _number_or_none(row["err_30"]) if available else None,
            "abs_err_30": _number_or_none(row["abs_err_30"]) if available else None,
            "within05": bool(row["within05"]) if available and pd.notna(row["within05"]) else None,
            "na_reason": reason,
        })
        if available:
            available_methods.append(method)

    best = find_best_methods(row_df.loc[row_df["method"].isin(available_methods)])
    scales = row_df["scale"].dropna()
    return {
        "university": str(first["university"]),
        "program_id": str(first["program_id"]),
        "program_name": str(first["program_name"]),
        "combo": str(first["combo"]),
        "year": year,
        "scale": int(scales.iloc[0]) if not scales.empty else None,
        "cutoff": _number_or_none(first["cutoff"]),
        "methods": methods,
        "closest_methods": [method for method in METHOD_ORDER if method in best],
    }


def format_forecast_table(
    row_df: pd.DataFrame, *, year: int
) -> tuple[pd.DataFrame, set[str], int | None]:
    """Format one selected row into five method rows, best-methods, and original scale."""
    if not row_df.empty:
        required = {
            "method", "is_main", "pred", "cutoff", "err_30", "abs_err_30", "within05", "scale",
        }
        missing = sorted(required - set(row_df.columns))
        if missing:
            raise ValueError(f"row_df is missing forecast column(s): {', '.join(missing)}")
        if row_df["method"].duplicated().any():
            raise ValueError("row_df contains duplicate forecast methods")
        by_method = row_df.set_index("method", drop=False)
        main_values = row_df["is_main"].dropna()
        non_main_early = year in (2023, 2024) and main_values.eq(0).any()
        scale_values = row_df["scale"].dropna()
        scale = int(scale_values.iloc[0]) if not scale_values.empty else None
        actual_source = row_df.iloc[0]
    else:
        by_method = pd.DataFrame()
        non_main_early = False
        scale = None
        actual_source = None

    output = []
    available_methods = []
    for method in METHOD_ORDER:
        row = by_method.loc[method] if method in by_method.index else None
        if non_main_early:
            reason = "no forecast"
        elif method in _ML_METHODS and year == 2023:
            reason = "only 1 training year"
        elif row is None or pd.isna(row["pred"]):
            reason = "no forecast"
        else:
            reason = ""
            available_methods.append(method)

        actual_row = row if row is not None else actual_source
        actual = _format_score(actual_row["cutoff"]) if actual_row is not None else "N/A"
        output.append({
            "method": method,
            "forecast": "N/A" if reason else _format_score(row["pred"]),
            "actual": actual,
            "err_30": "N/A" if reason else _format_score(row["err_30"]),
            "within05": "N/A" if reason else _format_within(row["within05"]),
            "na_reason": reason,
        })

    best_rows = row_df.loc[row_df["method"].isin(available_methods)] if available_methods else (
        row_df.iloc[0:0]
    )
    best_methods = find_best_methods(best_rows)
    return pd.DataFrame(output), best_methods, scale


def build_pm_explanation(pm_row: pd.Series) -> dict[str, str | list[str]]:
    """Build the standard percentile-mapping narrative and applicable special-case notes."""
    required = {
        "prev_year", "prev_combo", "prev_cutoff", "p_prev", "year", "pred", "cutoff",
        "status", "p_actual_clamped", "clamped", "flag_composite",
    }
    missing = sorted(required - set(pm_row.index))
    if missing:
        raise ValueError(f"pm_row is missing column(s): {', '.join(missing)}")

    previous_share = float(pm_row["p_prev"]) * 100
    template = (
        f"In {int(pm_row['prev_year'])}, the cutoff {float(pm_row['prev_cutoff']):.2f} was in "
        f"the **top {previous_share:.2f}%** of {pm_row['prev_combo']} candidates. In "
        f"{int(pm_row['year'])}, the top {previous_share:.2f}% starts at "
        f"{float(pm_row['pred']):.2f} → PM forecasts {float(pm_row['pred']):.2f}. "
        f"Actual cutoff: {float(pm_row['cutoff']):.2f}."
    )
    special_cases = []
    if pm_row["status"] == "ok_combo_switch":
        special_cases.append(f"Last year used combination {pm_row['prev_combo']}.")
    if bool(pm_row["p_actual_clamped"]):
        special_cases.append(
            "The actual cutoff exceeds the distribution max, likely because of priority "
            "points, so it cannot be placed on the curve."
        )
    if bool(pm_row["clamped"]):
        special_cases.append("PM's forecast hit the percentile table boundary.")
    if bool(pm_row["flag_composite"]):
        special_cases.append("The cutoff is a composite admission score, not an exam score only.")
    return {"template": template, "special_cases": special_cases}
