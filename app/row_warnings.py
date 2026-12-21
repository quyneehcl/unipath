"""F5 – warnings for one selected row, built only from data columns (requirements V4, F5).

Named row_warnings.py, not warnings.py: Streamlit puts app/ on sys.path, and a module called
`warnings` would shadow Python's standard library module of the same name.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

try:
    from app.ui_constants import combo_has_english
except ModuleNotFoundError:  # streamlit run app/webapp.py adds app/ to sys.path
    from ui_constants import combo_has_english  # type: ignore[no-redef]

METHODS = ["B1", "B2", "PM", "Ridge", "Hybrid"]
FALLBACK_STATUSES = {"ok_combo_switch", "fallback_main_prev"}


@dataclass(frozen=True)
class RowWarning:
    code: str   # stable id, e.g. "non_main" (useful for tests and icons)
    text: str
    section: str = "Why this row is different"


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
            "The school derives this alternate combination's cutoff from its main combination "
            f"plus an offset{off}. This row is excluded from overall results."))
    if _flag(rows, "formula_change"):
        out.append(RowWarning("formula_change",
            "The admission formula or score scale changed from the prior year. Ridge and Hybrid "
            "have no training row for this case; it remains in the test set."))
    combo = str(rows["combo"].iloc[0]) if "combo" in rows.columns else ""
    if _flag(rows, "flag_cert", 1) and combo_has_english(combo):
        out.append(RowWarning("flag_cert1",
            "This school converts language certificates into the English score of this "
            "combination, but the score distribution uses exam scores only. PM may "
            "underpredict."))
    if _flag(rows, "flag_cert", 2):
        out.append(RowWarning("flag_cert2",
            "The cutoff includes certificate bonus points, but the score distribution contains "
            "exam scores only. They are not on the same basis, so compare this row with that in "
            "mind."))
    if _flag(rows, "flag_composite"):
        out.append(RowWarning("composite",
            "This 2026 cutoff is a composite admission score, not an exam score alone. It is "
            "omitted from the robustness check."))
    if _flag(rows, "p_actual_clamped"):
        if _flag(rows, "is_main", 1):
            text = ("The actual cutoff is above the distribution's highest score. Its percentile "
                    "is clamped at the table edge; exclude this row from MAE_p, but keep it in "
                    "MAE and within ±0.5.")
        else:  # non-main rows are in no metric at all (see the non-main warning)
            text = ("The actual cutoff is above the distribution's highest score, so its "
                    "percentile is represented by the edge of the table.")
        out.append(RowWarning("p_actual_clamped", text, "Note"))
    if "clamped" in rows.columns:
        hit = rows[rows["clamped"] == 1].set_index("method")
        for m in [m for m in METHODS if m in hit.index]:
            if m == "PM":
                text = (f"PM's forecast ({hit.loc[m, 'pred']:.2f}) is at this year's percentile "
                        "table boundary because last year's percentile lies beyond its range. "
                        "Read it as a boundary estimate, not an exact percentile match.")
            else:
                text = (f"{m}'s forecast ({hit.loc[m, 'pred']:.2f}) lies outside this year's "
                        "score table, so its percentile is read at the table edge and its "
                        "percentile error is approximate. The forecast itself is unchanged.")
            out.append(RowWarning(f"clamped_{m}", text, "Note"))
    if "status" in rows.columns and rows["status"].isin(FALLBACK_STATUSES).any():
        who = [m for m in METHODS
               if m in set(rows.loc[rows["status"].isin(FALLBACK_STATUSES), "method"])]
        out.append(RowWarning("fallback",
            "No row exists for this combination in the prior year. These methods use the prior "
            f"year's main combination instead, so treat them as fallback estimates ({', '.join(who)})."))
    return out
