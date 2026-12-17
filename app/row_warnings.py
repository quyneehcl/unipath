"""F5 – warnings for one selected row, built only from data columns (requirements V4, F5).

Named row_warnings.py, not warnings.py: Streamlit puts app/ on sys.path, and a module called
`warnings` would shadow Python's standard library module of the same name.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

METHODS = ["B1", "B2", "PM", "Ridge", "Hybrid"]
FALLBACK_STATUSES = {"ok_combo_switch", "fallback_main_prev"}


@dataclass(frozen=True)
class RowWarning:
    code: str   # stable id, e.g. "non_main" (useful for tests and icons)
    text: str


def _flag(rows: pd.DataFrame, col: str, value: int = 1) -> bool:
    return col in rows.columns and bool((rows[col] == value).any())


def build_warnings(rows: pd.DataFrame) -> list[RowWarning]:
    """All warnings for one (year, program_id, combo); `rows` = that key's rows, any methods.
    Order follows the table in F5. Empty list when nothing applies or rows is empty."""
    if rows.empty:
        return []
    out: list[RowWarning] = []

    if _flag(rows, "is_main", 0):
        offset = rows["combo_offset"].dropna()
        off = f" (offset: {offset.iloc[0]})" if len(offset) else ""
        out.append(RowWarning("non_main",
            "Non-main combination: the school sets this cutoff from the main combination ± an "
            f"offset{off}. Not counted in the results."))
    if _flag(rows, "formula_change"):
        out.append(RowWarning("formula_change",
            "The formula or scale changed from last year. Ridge/Hybrid were not trained on this "
            "row, but it stays in the test set."))
    if _flag(rows, "flag_cert", 1):
        out.append(RowWarning("flag_cert1",
            "Certificates converted into the English score → PM may forecast too low for "
            "combinations with English."))
    if _flag(rows, "flag_cert", 2):
        # Neutral on purpose: in the data, PM on these rows is above the actual cutoff more
        # often than below (bias > 0), so no direction is claimed.
        out.append(RowWarning("flag_cert2",
            "The cutoff includes certificate bonus points, but the score distribution uses exam "
            "scores only, so the cutoff and the distribution are not on the same basis. Errors on "
            "this row may differ from rows without bonus points."))
    if _flag(rows, "flag_composite"):
        out.append(RowWarning("composite",
            "2026 composite admission score, not an exam score only. Dropped in the robustness check."))
    if _flag(rows, "p_actual_clamped"):
        if _flag(rows, "is_main", 1):
            text = ("The cutoff is above the highest score in the distribution. Excluded from "
                    "MAE_p, kept in MAE and within ±0.5.")
        else:  # non-main rows are in no metric at all (see the non-main warning)
            text = ("The cutoff is above the highest score in the distribution, so its "
                    "percentile is only the edge of the table.")
        out.append(RowWarning("p_actual_clamped", text))
    if "clamped" in rows.columns:
        hit = rows[rows["clamped"] == 1].set_index("method")
        for m in [m for m in METHODS if m in hit.index]:
            if m == "PM":
                text = (f"PM's forecast ({hit.loc[m, 'pred']:.2f}) is capped at the edge of "
                        "this year's percentile table: last year's percentile lies beyond the "
                        "range this year's table covers, so PM cannot map it exactly.")
            else:
                text = f"{m}'s forecast is outside the range of the percentile table."
            out.append(RowWarning(f"clamped_{m}", text))
    if "status" in rows.columns and rows["status"].isin(FALLBACK_STATUSES).any():
        who = [m for m in METHODS
               if m in set(rows.loc[rows["status"].isin(FALLBACK_STATUSES), "method"])]
        out.append(RowWarning("fallback",
            "No row for this combination last year; the forecast uses last year's main "
            f"combination ({', '.join(who)})."))
    return out
