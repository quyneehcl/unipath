from __future__ import annotations

import pandas as pd
import pytest

from app import tab1_logic
from app.ui_constants import METHOD_ORDER


def _filter_frame() -> pd.DataFrame:
    return pd.DataFrame([
        ("U1", "p1", "Alpha", "A00", 1, 2024),
        ("U1", "p1", "Alpha", "A00", 1, 2025),
        ("U1", "p1", "Alpha", "A01", 0, 2025),
        ("U1", "p2", "Beta", "B00", 1, 2024),
        ("U2", "p3", "Gamma", "C00", 1, 2026),
    ], columns=["university", "program_id", "program_name", "combo", "is_main", "year"])


def _default_frame() -> pd.DataFrame:
    rows = []
    for university, program_id, year, missing_method in (
        ("U1", "old", 2023, None),
        ("U2", "incomplete", 2026, "Ridge"),
        ("U3", "selected", 2025, None),
    ):
        for method in METHOD_ORDER:
            rows.append({
                "university": university,
                "program_id": program_id,
                "program_name": program_id,
                "combo": "A00",
                "year": year,
                "method": method,
                "is_main": 1,
                "pred": None if method == missing_method else 20.0,
                "pred_30": None if method == missing_method else 20.0,
            })
    return pd.DataFrame(rows)


def _table_rows(
    methods: tuple[str, ...] = METHOD_ORDER, *, is_main: int = 1, scale: int = 40,
    year: int = 2025,
) -> pd.DataFrame:
    return pd.DataFrame([
        {
            "method": method,
            "university": "U1",
            "program_id": "p1",
            "program_name": "Alpha",
            "combo": "A00",
            "year": year,
            "is_main": is_main,
            "pred": 20.456,
            "cutoff": 20.1,
            "err_30": -0.456,
            "abs_err_30": 0.456,
            "within05": True,
            "scale": scale,
        }
        for method in methods
    ])


def test_default_selection_requires_complete_main_rows_in_2024_to_2026() -> None:
    assert tab1_logic.pick_default_selection(_default_frame()) == ("U3", "selected", "A00", 2025)


def test_default_selection_raises_when_no_complete_main_row_exists() -> None:
    forecasts = _default_frame()
    forecasts["pred"] = None

    with pytest.raises(ValueError, match="complete main forecast row"):
        tab1_logic.pick_default_selection(forecasts)


def test_filter_options_preserve_valid_choices_and_label_non_main_combos() -> None:
    options = tab1_logic.get_filter_options(
        _filter_frame(), university="U1", program_id="p1", combo="A01", year=2025
    )

    assert options["university"] == "U1"
    assert options["program_id"] == "p1"
    assert options["combo"] == "A01"
    assert options["year"] == 2025
    assert [item["program_id"] for item in options["programs"]] == ["p1", "p2"]
    assert [item["label"] for item in options["combos"]] == [
        "A00 (Mathematics, Physics, Chemistry)",
        "A01 (Mathematics, Physics, English) (alternate)",
    ]
    assert options["empty"] is False


def test_filter_options_labels_unknown_combinations_as_subject_groups() -> None:
    forecasts = pd.concat(
        [
            _filter_frame(),
            pd.DataFrame(
                [("U1", "p1", "Alpha", "X06", 0, 2025)],
                columns=[
                    "university", "program_id", "program_name", "combo", "is_main", "year",
                ],
            ),
        ],
        ignore_index=True,
    )

    options = tab1_logic.get_filter_options(
        forecasts, university="U1", program_id="p1", combo="X06", year=2025
    )

    assert [item["label"] for item in options["combos"]] == [
        "A00 (Mathematics, Physics, Chemistry)",
        "A01 (Mathematics, Physics, English) (alternate)",
        "X06 (Mathematics, Physics, Computer Science) (alternate)",
    ]


def test_filter_options_reset_invalid_downstream_choices_to_first_valid_option() -> None:
    options = tab1_logic.get_filter_options(
        _filter_frame(), university="U1", program_id="p1", combo="missing", year=2023
    )

    assert options["program_id"] == "p1"
    assert options["combo"] == "A00"
    assert options["year"] == 2024


def test_filter_options_cascade_upstream_changes() -> None:
    options = tab1_logic.get_filter_options(
        _filter_frame(), university="U2", program_id="p1", combo="A00", year=2025
    )

    assert options["university"] == "U2"
    assert options["program_id"] == "p3"
    assert options["combo"] == "C00"
    assert options["year"] == 2026


def test_filter_options_returns_empty_state_when_no_rows_match() -> None:
    empty_frame = _filter_frame().iloc[0:0]
    options = tab1_logic.get_filter_options(
        empty_frame, university=None, program_id=None, combo=None, year=None
    )

    assert options["empty"] is True
    assert options["universities"] == []
    assert options["programs"] == []
    assert options["combos"] == []
    assert options["years"] == []
    assert options["university"] is None
    assert options["program_id"] is None
    assert options["combo"] is None
    assert options["year"] is None


def test_initial_filter_options_accepts_query_values_and_defaults_invalid_values() -> None:
    forecasts = _default_frame()

    linked = tab1_logic.initial_filter_options(
        forecasts,
        {"university": "U1", "program_id": "old", "combo": "A00", "year": "2023"},
    )
    invalid = tab1_logic.initial_filter_options(
        forecasts,
        {"university": "missing", "program_id": "missing", "combo": "missing", "year": "bad"},
    )

    assert (linked["university"], linked["program_id"], linked["year"]) == (
        "U1", "old", 2023,
    )
    assert (invalid["university"], invalid["program_id"], invalid["year"]) == (
        "U3", "selected", 2025,
    )


def test_find_best_methods_compares_unrounded_errors_and_keeps_exact_ties() -> None:
    rows = pd.DataFrame({
        "method": ["B1", "B2", "PM", "Ridge"],
        "abs_err_30": [0.454, 0.451, 0.451, None],
    })

    assert tab1_logic.find_best_methods(rows) == {"B2", "PM"}


def test_find_best_methods_keeps_errors_within_tie_tolerance() -> None:
    rows = pd.DataFrame({
        "method": ["B1", "B2", "PM"],
        "abs_err_30": [0.2, 0.2 + 0.5e-9, 0.2 + 2e-9],
    })

    assert tab1_logic.find_best_methods(rows) == {"B1", "B2"}


def test_find_best_methods_returns_empty_set_when_no_error_is_valid() -> None:
    rows = pd.DataFrame({"method": ["B1", "PM"], "abs_err_30": [None, float("nan")]})

    assert tab1_logic.find_best_methods(rows) == set()


@pytest.mark.parametrize("scale", (30, 40))
def test_build_row_summary_preserves_stored_scores_and_errors(scale: int) -> None:
    summary = tab1_logic.build_row_summary(_table_rows(scale=scale))

    assert summary["scale"] == scale
    assert summary["cutoff"] == 20.1
    assert summary["methods"][0] == {
        "method": "B1",
        "available": True,
        "forecast": 20.456,
        "err_30": -0.456,
        "abs_err_30": 0.456,
        "within05": True,
        "na_reason": "",
    }


def test_build_row_summary_marks_missing_pm_unavailable() -> None:
    summary = tab1_logic.build_row_summary(
        _table_rows(methods=("B1", "B2", "Ridge", "Hybrid"))
    )
    pm = next(method for method in summary["methods"] if method["method"] == "PM")

    assert pm["available"] is False
    assert pm["forecast"] is None
    assert pm["na_reason"] == "No forecast from PM for this row"
    assert "PM" not in summary["closest_methods"]


def test_build_row_summary_explains_2023_ml_unavailability() -> None:
    summary = tab1_logic.build_row_summary(
        _table_rows(methods=("B1", "B2", "PM"), year=2023)
    )
    ridge = next(method for method in summary["methods"] if method["method"] == "Ridge")

    assert ridge["available"] is False
    assert ridge["na_reason"] == (
        "No forecast: Ridge starts in 2024 (only 1 training year for 2023)"
    )


def test_build_row_summary_explains_missing_alternate_method() -> None:
    summary = tab1_logic.build_row_summary(
        _table_rows(methods=("B1",), is_main=0)
    )
    pm = next(method for method in summary["methods"] if method["method"] == "PM")

    assert pm["na_reason"] == (
        "No forecast: PM does not forecast this alternate combination in 2025"
    )


def test_format_forecast_table_orders_methods_and_formats_scores_to_two_decimals() -> None:
    table, best_methods, scale = tab1_logic.format_forecast_table(_table_rows(), year=2025)

    assert table["method"].tolist() == list(METHOD_ORDER)
    assert table.loc[0, "forecast"] == "20.46"
    assert table.loc[0, "actual"] == "20.10"
    assert table.loc[0, "err_30"] == "−0.46"
    assert table.loc[0, "within05"] == "Yes"
    assert best_methods == set(METHOD_ORDER)
    assert scale == 40


def test_format_forecast_table_explains_unavailable_2023_methods() -> None:
    rows = _table_rows(methods=("B1", "B2", "PM"))
    table, best_methods, scale = tab1_logic.format_forecast_table(rows, year=2023)
    indexed = table.set_index("method")

    assert len(table) == len(METHOD_ORDER)
    assert indexed.loc["Ridge", "forecast"] == "N/A"
    assert indexed.loc["Ridge", "na_reason"] == "only 1 training year"
    assert indexed.loc["Hybrid", "na_reason"] == "only 1 training year"
    assert indexed.loc["B1", "forecast"] == "20.46"
    assert best_methods == {"B1", "B2", "PM"}
    assert scale == 40


def test_format_forecast_table_marks_non_main_2023_2024_as_unavailable() -> None:
    table, best_methods, _ = tab1_logic.format_forecast_table(
        _table_rows(is_main=0), year=2024
    )

    assert table["forecast"].eq("N/A").all()
    assert table["na_reason"].eq("no forecast").all()
    assert best_methods == set()


def test_format_forecast_table_explains_an_unexpected_missing_method() -> None:
    table, best_methods, _ = tab1_logic.format_forecast_table(
        _table_rows(methods=("B1", "B2", "Ridge", "Hybrid")), year=2025
    )
    indexed = table.set_index("method")

    assert indexed.loc["PM", "forecast"] == "N/A"
    assert indexed.loc["PM", "na_reason"] == "no forecast"
    assert best_methods == {"B1", "B2", "Ridge", "Hybrid"}
