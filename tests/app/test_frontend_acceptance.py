from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from app import data_loader, row_warnings
from app.ui_constants import METHOD_ORDER


ROOT = Path(__file__).resolve().parents[2]
_SOURCE_FILES = (
    "forecasts_baseline.csv",
    "forecasts_pm.csv",
    "forecasts_ml.csv",
)
_COMPARE_COLUMNS = [
    "method", "year", "program_id", "combo", "is_main", "pred_30", "actual_30", "err_30",
]


@pytest.fixture(scope="module")
def real_forecasts() -> pd.DataFrame:
    result = data_loader.load_forecasts()
    assert result.error is None, result.error
    assert isinstance(result.data, pd.DataFrame)
    return result.data


@pytest.fixture(scope="module")
def processed_forecasts() -> pd.DataFrame:
    frames = [
        pd.read_csv(ROOT / "data" / "processed" / filename)
        for filename in _SOURCE_FILES
    ]
    return pd.concat(frames, ignore_index=True)


def _assert_matches_processed(
    real: pd.DataFrame,
    processed: pd.DataFrame,
    *,
    years: tuple[int, ...],
    program_id: str,
    combo: str,
    methods: tuple[str, ...] | None = None,
) -> pd.DataFrame:
    selection = (
        real["year"].isin(years)
        & real["program_id"].eq(program_id)
        & real["combo"].eq(combo)
    )
    source_selection = (
        processed["year"].isin(years)
        & processed["program_id"].eq(program_id)
        & processed["combo"].eq(combo)
    )
    if methods is not None:
        selection &= real["method"].isin(methods)
        source_selection &= processed["method"].isin(methods)

    actual_rows = real.loc[selection, _COMPARE_COLUMNS].sort_values(
        ["year", "method"], kind="stable"
    ).reset_index(drop=True)
    source_rows = processed.loc[source_selection, _COMPARE_COLUMNS].sort_values(
        ["year", "method"], kind="stable"
    ).reset_index(drop=True)
    pd.testing.assert_frame_equal(
        actual_rows,
        source_rows,
        check_dtype=False,
        check_exact=False,
        rtol=1e-10,
        atol=1e-10,
    )
    return actual_rows


def test_golden_main_rows_match_all_five_processed_methods(
    real_forecasts: pd.DataFrame, processed_forecasts: pd.DataFrame
) -> None:
    rows = _assert_matches_processed(
        real_forecasts,
        processed_forecasts,
        years=(2024, 2025, 2026),
        program_id="BKHN_EE1",
        combo="A00",
        methods=METHOD_ORDER,
    )

    assert len(rows) == 15
    assert rows["is_main"].eq(1).all()
    assert set(rows["method"]) == set(METHOD_ORDER)


def test_golden_2023_rows_have_no_ridge_or_hybrid_forecast(
    real_forecasts: pd.DataFrame, processed_forecasts: pd.DataFrame
) -> None:
    rows = _assert_matches_processed(
        real_forecasts,
        processed_forecasts,
        years=(2023,),
        program_id="BKHN_EE1",
        combo="A00",
    )

    assert set(rows["method"]) == {"B1", "B2", "PM"}
    assert not {"Ridge", "Hybrid"} & set(rows["method"])


def test_golden_simultaneous_warning_row_matches_processed_source(
    real_forecasts: pd.DataFrame, processed_forecasts: pd.DataFrame
) -> None:
    _assert_matches_processed(
        real_forecasts,
        processed_forecasts,
        years=(2025,),
        program_id="HCMUS_7480101_TT",
        combo="A01",
    )
    rows = real_forecasts.loc[
        real_forecasts["year"].eq(2025)
        & real_forecasts["program_id"].eq("HCMUS_7480101_TT")
        & real_forecasts["combo"].eq("A01")
    ]
    warnings = row_warnings.build_warnings(rows)

    assert len(warnings) >= 3
    assert any("alternate combination's cutoff" in item.text for item in warnings)
    assert any("Certificate scores are converted" in item.text for item in warnings)
    assert any("percentile is represented by the edge" in item.text for item in warnings)


@pytest.mark.parametrize("program_id", ("HCMUE_7140217", "HNUE_7140217"))
def test_golden_clamped_c00_actuals_match_processed_source(
    real_forecasts: pd.DataFrame,
    processed_forecasts: pd.DataFrame,
    program_id: str,
) -> None:
    _assert_matches_processed(
        real_forecasts,
        processed_forecasts,
        years=(2026,),
        program_id=program_id,
        combo="C00",
        methods=METHOD_ORDER,
    )
    rows = real_forecasts.loc[
        real_forecasts["year"].eq(2026)
        & real_forecasts["program_id"].eq(program_id)
        & real_forecasts["combo"].eq("C00")
    ]

    assert len(rows) == len(METHOD_ORDER)
    assert rows["p_actual_clamped"].eq(1).all()


def test_golden_non_main_combination_matches_processed_source(
    real_forecasts: pd.DataFrame, processed_forecasts: pd.DataFrame
) -> None:
    rows = _assert_matches_processed(
        real_forecasts,
        processed_forecasts,
        years=(2023,),
        program_id="HNUE_7140217",
        combo="D01",
    )

    assert not rows.empty
    assert rows["is_main"].eq(0).all()
    labels = data_loader.combos(real_forecasts, "HNUE_7140217").set_index("combo")["label"]
    assert labels.loc["D01"] == "D01 (alternate)"


def test_rq1_and_rq3_headlines_match_report_results() -> None:
    reports = pd.read_csv(ROOT / "reports" / "results.csv", dtype={"year": str})
    expected = {
        "RQ1": ("2023-2026", {"B1": 0.875, "B2": 0.833, "PM": 0.814}),
        "RQ3": (
            "2024-2026",
            {"B1": 0.925, "B2": 0.898, "PM": 0.852, "Ridge": 0.965, "Hybrid": 0.841},
        ),
    }

    for test_set, (period, values) in expected.items():
        rows = reports.loc[
            reports["analysis"].eq("main")
            & reports["test_set"].eq(test_set)
            & reports["subset"].eq("all")
            & reports["period"].eq(period)
            & reports["year"].eq("all")
            & reports["field"].eq("all")
            & reports["metric"].eq("MAE")
            & reports["ci_lo"].isna()
        ].set_index("method")["value"]
        for method, value in values.items():
            assert rows.loc[method] == pytest.approx(value, abs=0.001)
