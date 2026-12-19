from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest


_METHODS = ("B1", "B2", "PM", "Ridge", "Hybrid")
_FORECAST_COLUMNS = [
    "method", "year", "program_id", "combo", "is_main", "pred", "pred_30", "actual_30",
    "err_30", "abs_err_30", "within05", "p_err", "clamped", "university", "program_name",
    "field", "scale", "cutoff", "dist_id", "p_actual", "p_actual_clamped", "formula_change",
    "flag_cert", "combo_offset", "status", "flag_composite", "prev_year", "prev_combo",
    "prev_cutoff", "prev_scale", "p_prev", "prev_dist_id", "p_shift", "formula_change_any",
]
_CUTOFF_COLUMNS = [
    "year", "program_id", "university", "program_name", "field", "combo_main", "combos",
    "row_type", "cutoff", "scale", "cutoff_30", "formula", "formula_change",
    "formula_change_any", "flag_cert", "combo_offset", "source_url", "note",
]
_PERCENTILE_COLUMNS = ["year", "dist_id", "score", "n_ge", "n_eq", "p_upper", "N"]
_RESULT_COLUMNS = [
    "analysis", "test_set", "subset", "period", "year", "field", "method", "metric", "value",
    "ci_lo", "ci_hi", "significant", "n",
]
_RQ2_MAE_COLUMNS = [
    "year", "method", "n", "MAE", "within05", "bias", "ci_lo", "ci_hi", "significant",
]
_RQ2_COMBO_COLUMNS = [
    "year", "combo_group", "method", "n", "abs_dlogN", "d_mean", "d_top10", "MAE", "bias",
]
_RQ2_REGRESSION_COLUMNS = [
    "sample", "method", "year", "n_rows", "n_groups", "x_range", "slope", "intercept",
]
_RQ2_ROWS_COLUMNS = [
    "method", "year", "program_id", "university", "program_name", "field", "combo", "is_main",
    "err_30", "prev_dist_id", "N_t", "mean_t", "top10_t", "N_prev", "mean_prev", "top10_prev",
    "dlogN", "abs_dlogN", "d_mean", "d_top10", "dist_id", "combo_group", "abs_err",
]
_RQ2_STATS_COLUMNS = ["year", "dist_id", "combo", "scale", "N", "mean_30", "top10_30"]


@pytest.fixture
def sample_data_app(tmp_path: Path) -> Path:
    """Write deterministic, schema-matched synthetic exports for app tests."""
    data_dir = tmp_path / "data" / "app"
    data_dir.mkdir(parents=True)

    scenarios = [
        {"name": "composite", "year": 2026, "flag_composite": 1},
        {"name": "actual-clamped", "year": 2026, "p_actual_clamped": 1},
        {"name": "formula-change", "year": 2025, "formula_change": 1},
        {"name": "combo-switch", "year": 2025, "status": "ok_combo_switch"},
        {"name": "forecast-clamped", "year": 2025, "clamped_method": "B2"},
        {"name": "certificate-2", "year": 2026, "flag_cert": 2},
        {
            "name": "simultaneous",
            "year": 2026,
            "is_main": 0,
            "combo_offset": "+0.50 so với A00",
            "formula_change": 1,
            "flag_cert": 1,
            "flag_composite": 1,
            "p_actual_clamped": 1,
            "clamped_method": "PM",
            "status": "fallback_main_prev",
        },
    ]
    forecasts = []
    for index, scenario in enumerate(scenarios):
        program_id = f"synthetic-{scenario['name']}"
        combo = "A00"
        for method in _METHODS:
            forecasts.append({
                "method": method,
                "year": scenario["year"],
                "program_id": program_id,
                "combo": combo,
                "is_main": scenario.get("is_main", 1),
                "pred": 20.0 + index,
                "pred_30": 20.0 + index,
                "actual_30": 20.0,
                "err_30": float(index),
                "abs_err_30": float(index),
                "within05": index == 0,
                "p_err": 0.0,
                "clamped": int(method == scenario.get("clamped_method")),
                "university": f"Synthetic University {index + 1}",
                "program_name": f"Synthetic Program {index + 1}",
                "field": "Synthetic Field",
                "scale": 30,
                "cutoff": 20.0,
                "dist_id": f"synthetic-{scenario['year']}",
                "p_actual": 0.2,
                "p_actual_clamped": scenario.get("p_actual_clamped", 0),
                "formula_change": scenario.get("formula_change", 0),
                "formula_change_any": scenario.get("formula_change", 0),
                "flag_cert": scenario.get("flag_cert", 0),
                "combo_offset": scenario.get("combo_offset"),
                "status": scenario.get("status", "ok"),
                "flag_composite": scenario.get("flag_composite", 0),
                "prev_year": scenario["year"] - 1,
                "prev_combo": combo,
                "prev_cutoff": 20.0,
                "prev_scale": 30,
                "p_prev": 0.2,
                "prev_dist_id": f"synthetic-{scenario['year'] - 1}",
                "p_shift": 0.0,
            })
    _write_parquet(data_dir, "forecasts.parquet", _FORECAST_COLUMNS, forecasts)

    cutoffs = [
        {
            "year": year,
            "program_id": "synthetic-composite",
            "university": "Synthetic University",
            "program_name": "Synthetic Program",
            "field": "Synthetic Field",
            "combo_main": "A00",
            "combos": "A00|A01|B00|C00",
            "row_type": "per_combo",
            "cutoff": 20.0 + year - 2023,
            "scale": 30,
            "cutoff_30": 20.0 + year - 2023,
            "formula": "A00",
            "formula_change": int(year == 2025),
            "formula_change_any": int(year == 2025),
            "flag_cert": 0,
            "combo_offset": None,
            "source_url": "https://example.invalid/synthetic",
            "note": None,
        }
        for year in range(2023, 2027)
    ]
    _write_parquet(data_dir, "cutoffs.parquet", _CUTOFF_COLUMNS, cutoffs)

    percentile_rows = [
        {
            "year": year,
            "dist_id": f"synthetic-{year}",
            "score": float(score),
            "n_ge": int((100 - score) / 10),
            "n_eq": 10,
            "p_upper": 1 - score / 100,
            "N": 100,
        }
        for year in range(2021, 2027)
        for score in (0, 20, 40, 60, 80, 100)
    ]
    _write_parquet(data_dir, "percentile_tables.parquet", _PERCENTILE_COLUMNS, percentile_rows)

    result_rows = []
    for test_set, period, year in (("RQ1", "2023-2026", "all"), ("RQ3", "2024-2026", "all")):
        for method in _METHODS:
            result_rows.append(_result_row(
                test_set, period, year, method, "MAE", 0.5, None, None, 144 if test_set == "RQ1" else 108
            ))
        result_rows.append(_result_row(
            test_set, period, year, "PM-B1", "diff_MAE", 0.1, 0.01, 0.2,
            144 if test_set == "RQ1" else 108,
        ))
    _write_csv(data_dir, "results.csv", _RESULT_COLUMNS, result_rows)
    _write_csv(data_dir, "rq3_summary.csv", _RESULT_COLUMNS, [
        row for row in result_rows if row["test_set"] == "RQ3"
    ])

    rq2_mae = []
    for year in range(2023, 2027):
        for method, mae in (("B1", 0.5), ("PM", 0.4)):
            rq2_mae.append({
                "year": year, "method": method, "n": 10, "MAE": mae, "within05": 0.6,
                "bias": 0.0, "ci_lo": None, "ci_hi": None, "significant": None,
            })
        rq2_mae.append({
            "year": year, "method": "PM-B1", "n": 10, "MAE": -0.1, "within05": None,
            "bias": None, "ci_lo": -0.2, "ci_hi": 0.0, "significant": False,
        })
    _write_csv(data_dir, "rq2_mae_by_year.csv", _RQ2_MAE_COLUMNS, rq2_mae)

    combos = ("A00", "A01", "B00", "C00")
    rq2_combo = []
    rq2_rows = []
    rq2_stats = []
    for year in range(2023, 2027):
        for combo_index, combo in enumerate(combos):
            for method in ("B1", "PM"):
                rq2_combo.append({
                    "year": year, "combo_group": combo, "method": method, "n": 5,
                    "abs_dlogN": 0.05 * combo_index, "d_mean": 0.1 * combo_index,
                    "d_top10": 0.2 * combo_index, "MAE": 0.5, "bias": 0.0,
                })
                rq2_rows.append({
                    "method": method, "year": year,
                    "program_id": f"synthetic-rq2-{year}-{combo}",
                    "university": f"Synthetic University {combo_index + 1}",
                    "program_name": f"Synthetic Program {combo_index + 1}",
                    "field": "Synthetic Field",
                    "combo": combo, "is_main": int(combo == "A00"),
                    "err_30": 0.5 + combo_index / 10,
                    "prev_dist_id": f"synthetic-{year - 1}",
                    "N_t": 100, "mean_t": 15.0, "top10_t": 20.0,
                    "N_prev": 90, "mean_prev": 14.5, "top10_prev": 19.5,
                    "dlogN": 0.05 * combo_index,
                    "combo_group": combo, "abs_dlogN": 0.05 * combo_index,
                    "d_mean": 0.1 * combo_index, "d_top10": 0.2 * combo_index,
                    "dist_id": f"synthetic-{year}",
                    "abs_err": 0.5 + combo_index / 10,
                })
            rq2_stats.append({
                "year": year, "dist_id": f"synthetic-{year}", "combo": combo,
                "scale": 30, "N": 100, "mean_30": 15.0, "top10_30": 20.0,
            })
    _write_csv(data_dir, "rq2_by_combo.csv", _RQ2_COMBO_COLUMNS, rq2_combo)
    _write_csv(data_dir, "rq2_rows.csv", _RQ2_ROWS_COLUMNS, rq2_rows)
    _write_csv(data_dir, "rq2_combo_stats.csv", _RQ2_STATS_COLUMNS, rq2_stats)

    regression = []
    for year in range(2023, 2027):
        for method in ("B1", "PM"):
            regression.append({
                "sample": "all", "method": method, "year": year, "n_rows": 20,
                "n_groups": 4, "x_range": 0.2 if year == 2025 else 0.02,
                "slope": 0.46 if method == "B1" else 0.98, "intercept": 0.1,
            })
    for method, slope in (("B1", 4.24), ("PM", -1.67)):
        regression.append({
            "sample": "drop_B00", "method": method, "year": 2025, "n_rows": 15,
            "n_groups": 3, "x_range": 0.19, "slope": slope, "intercept": 0.1,
        })
    _write_csv(data_dir, "rq2_regression.csv", _RQ2_REGRESSION_COLUMNS, regression)

    coef_path = data_dir / "rq3_coef_importance.csv"
    pd.DataFrame(
        {"Hybrid": [0.5, 0.3], "Ridge": [0.4, 0.2]},
        index=pd.Index(["synthetic_feature_a", "synthetic_feature_b"], name="feature"),
    ).to_csv(coef_path, encoding="utf-8-sig")

    files = [
        "forecasts.parquet", "cutoffs.parquet", "percentile_tables.parquet", "results.csv",
        "rq2_mae_by_year.csv", "rq2_by_combo.csv", "rq2_regression.csv", "rq2_rows.csv",
        "rq2_combo_stats.csv", "rq3_summary.csv", "rq3_coef_importance.csv",
    ]
    metadata = {
        "commit": "synthetic",
        "exported_at": "2026-01-01T00:00:00Z",
        "pipeline_check": "passed",
        "n_rows": {name: _row_count(data_dir / name) for name in files},
    }
    (data_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return data_dir


def _result_row(
    test_set: str,
    period: str,
    year: str,
    method: str,
    metric: str,
    value: float,
    ci_lo: float | None,
    ci_hi: float | None,
    n: int,
) -> dict[str, object]:
    return {
        "analysis": "main", "test_set": test_set, "subset": "all", "period": period,
        "year": year, "field": "all", "method": method, "metric": metric, "value": value,
        "ci_lo": ci_lo, "ci_hi": ci_hi, "significant": ci_lo is not None and ci_hi is not None,
        "n": n,
    }


def _write_parquet(
    directory: Path, name: str, columns: list[str], rows: list[dict[str, object]]
) -> None:
    pd.DataFrame(rows, columns=columns).to_parquet(directory / name, index=False)


def _write_csv(
    directory: Path, name: str, columns: list[str], rows: list[dict[str, object]]
) -> None:
    pd.DataFrame(rows, columns=columns).to_csv(directory / name, index=False, encoding="utf-8-sig")


def _row_count(path: Path) -> int:
    if path.suffix == ".parquet":
        return len(pd.read_parquet(path))
    if path.name == "rq3_coef_importance.csv":
        return len(pd.read_csv(path, index_col=0))
    return len(pd.read_csv(path))
