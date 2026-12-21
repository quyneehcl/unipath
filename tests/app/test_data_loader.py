from __future__ import annotations

import ast
import json
import logging
import os
from pathlib import Path

import pandas as pd

from app import data_loader
from app.ui_constants import METHOD_ORDER


def test_get_data_dir_resolves_repo_data_app() -> None:
    expected = Path(__file__).resolve().parents[2] / "data" / "app"
    assert data_loader.get_data_dir() == expected


def test_loaders_return_valid_load_results(sample_data_app: Path, monkeypatch) -> None:
    monkeypatch.setattr(data_loader, "get_data_dir", lambda: sample_data_app)

    meta = data_loader.load_metadata()
    assert isinstance(meta, data_loader.LoadResult)
    assert meta.error is None
    assert isinstance(meta.data, dict)
    assert meta.data["commit"] == "synthetic"

    for loader in (
        data_loader.load_forecasts,
        data_loader.load_cutoffs,
        data_loader.load_percentile_tables,
        data_loader.load_results,
    ):
        res = loader()
        assert isinstance(res, data_loader.LoadResult)
        assert res.error is None
        assert isinstance(res.data, pd.DataFrame)
        assert not res.data.empty

    rq2 = data_loader.load_rq2_bundle()
    assert set(rq2) == {"mae_by_year", "by_combo", "regression", "rows", "combo_stats"}
    assert all(isinstance(v, data_loader.LoadResult) and v.error is None for v in rq2.values())

    rq3 = data_loader.load_rq3_bundle()
    assert set(rq3) == {"summary", "coef_importance"}
    assert all(isinstance(v, data_loader.LoadResult) and v.error is None for v in rq3.values())


def test_missing_file_returns_named_error(sample_data_app: Path, monkeypatch) -> None:
    monkeypatch.setattr(data_loader, "get_data_dir", lambda: sample_data_app)
    (sample_data_app / "forecasts.parquet").unlink()

    res = data_loader.load_forecasts()
    assert isinstance(res, data_loader.LoadResult)
    assert res.data is None
    assert res.error is not None
    assert "forecasts.parquet" in res.error

    (sample_data_app / "rq2_regression.csv").unlink()
    rq2 = data_loader.load_rq2_bundle()
    assert rq2["regression"].data is None
    assert rq2["regression"].error is not None
    assert "rq2_regression.csv" in rq2["regression"].error
    assert rq2["mae_by_year"].error is None


def test_missing_column_returns_file_and_column_names(sample_data_app: Path, monkeypatch) -> None:
    monkeypatch.setattr(data_loader, "get_data_dir", lambda: sample_data_app)
    path = sample_data_app / "forecasts.parquet"
    df = pd.read_parquet(path).drop(columns=["abs_err_30"])
    df.to_parquet(path, index=False)

    res = data_loader.load_forecasts()
    assert res.data is None
    assert res.error is not None
    assert "forecasts.parquet" in res.error
    assert "abs_err_30" in res.error


def test_combos_labels_alternates_and_unknown_subject_groups() -> None:
    forecasts = pd.DataFrame([
        {"program_id": "p1", "combo": "A00", "is_main": 1},
        {"program_id": "p1", "combo": "X06", "is_main": 0},
    ])

    labels = data_loader.combos(forecasts, "p1").set_index("combo")["label"]

    assert labels.loc["A00"] == "A00"
    assert labels.loc["X06"] == "Subject group X06 (alternate)"


def test_duplicate_forecast_key_rejected(sample_data_app: Path, monkeypatch) -> None:
    monkeypatch.setattr(data_loader, "get_data_dir", lambda: sample_data_app)
    path = sample_data_app / "forecasts.parquet"
    df = pd.read_parquet(path)
    dup_df = pd.concat([df, df.iloc[[0]]], ignore_index=True)
    dup_df.to_parquet(path, index=False)

    meta_path = sample_data_app / "metadata.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["n_rows"]["forecasts.parquet"] = len(dup_df)
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    res = data_loader.load_forecasts()
    assert res.data is None
    assert res.error is not None
    assert "forecasts.parquet" in res.error
    assert "duplicate" in res.error.lower()


def test_row_forecasts_filters_exact_key_in_method_order(
    sample_data_app: Path, monkeypatch
) -> None:
    monkeypatch.setattr(data_loader, "get_data_dir", lambda: sample_data_app)
    res = data_loader.load_forecasts()
    assert res.error is None
    shuffled = res.data.iloc[::-1].reset_index(drop=True)

    sliced = data_loader.row_forecasts(
        shuffled,
        year=2026,
        program_id="synthetic-composite",
        combo="A00",
    )
    assert list(sliced["method"]) == list(METHOD_ORDER)
    assert (sliced["year"] == 2026).all()
    assert (sliced["program_id"] == "synthetic-composite").all()
    assert (sliced["combo"] == "A00").all()

    partial = shuffled[
        ~(
            (shuffled["program_id"] == "synthetic-composite")
            & (shuffled["method"].isin(["Ridge", "Hybrid"]))
        )
    ]
    sliced_partial = data_loader.row_forecasts(
        partial,
        year=2026,
        program_id="synthetic-composite",
        combo="A00",
    )
    assert list(sliced_partial["method"]) == ["B1", "B2", "PM"]


def test_no_src_imports_in_app() -> None:
    app_dir = Path(__file__).resolve().parents[2] / "app"
    for py_file in app_dir.glob("*.py"):
        source = py_file.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("src"), f"{py_file} imports {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                assert not module.startswith("src"), f"{py_file} imports from {module}"
        assert "data/raw" not in source
        assert "diemthi21-26raw" not in source


def test_schemas_match_reconciled_exports() -> None:
    expected = {
        "forecasts.parquet": {
            "method", "year", "program_id", "combo", "is_main", "pred", "pred_30", "actual_30",
            "err_30", "p_err", "clamped", "university", "program_name", "field", "scale",
            "cutoff", "dist_id", "p_actual", "p_actual_clamped", "formula_change", "flag_cert",
            "combo_offset", "status", "prev_year", "prev_combo", "prev_cutoff", "prev_scale",
            "p_prev", "prev_dist_id", "p_shift", "formula_change_any", "abs_err_30", "within05",
            "flag_composite",
        },
        "cutoffs.parquet": {
            "year", "program_id", "university", "program_name", "field", "combo_main", "combos",
            "row_type", "cutoff", "scale", "cutoff_30", "formula", "formula_change",
            "formula_change_any", "flag_cert", "combo_offset", "source_url", "note",
        },
        "percentile_tables.parquet": {
            "year", "dist_id", "score", "n_ge", "n_eq", "p_upper", "N",
        },
        "rq2_by_combo.csv": {
            "year", "combo_group", "method", "n", "abs_dlogN", "d_mean", "d_top10", "MAE", "bias",
        },
        "rq2_rows.csv": {
            "method", "year", "program_id", "university", "program_name", "field", "combo",
            "is_main", "err_30", "prev_dist_id", "N_t", "mean_t", "top10_t", "N_prev",
            "mean_prev", "top10_prev", "dlogN", "abs_dlogN", "d_mean", "d_top10", "dist_id",
            "combo_group", "abs_err",
        },
    }

    for filename, columns in expected.items():
        assert set(data_loader.SCHEMAS[filename]) == columns


def test_file_mtime_invalidates_cached_data(sample_data_app: Path, monkeypatch) -> None:
    monkeypatch.setattr(data_loader, "get_data_dir", lambda: sample_data_app)
    path = sample_data_app / "results.csv"
    original = data_loader.load("results.csv")
    new_value = float(original.iloc[0]["value"]) + 123.0
    original.loc[0, "value"] = new_value
    original.to_csv(path, index=False, encoding="utf-8-sig")
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 2_000_000_000))

    refreshed = data_loader.load("results.csv")

    assert float(refreshed.iloc[0]["value"]) == new_value


def test_unknown_forecast_categories_warn_without_rejecting_data(
    sample_data_app: Path, monkeypatch, caplog
) -> None:
    monkeypatch.setattr(data_loader, "get_data_dir", lambda: sample_data_app)
    path = sample_data_app / "forecasts.parquet"
    forecasts = pd.read_parquet(path)
    forecasts.loc[0, "method"] = "Unexpected"
    forecasts.loc[0, "status"] = "unexpected_status"
    forecasts.loc[0, "p_actual_clamped"] = 1
    forecasts.to_parquet(path, index=False)

    with caplog.at_level(logging.WARNING, logger="app.data_loader"):
        result = data_loader.load_forecasts()

    assert result.error is None
    assert isinstance(result.data, pd.DataFrame)
    assert result.data.loc[0, "method"] == "Unexpected"
    assert result.data.loc[0, "status"] == "unexpected_status"
    assert "Unexpected" in caplog.text
    assert "unexpected_status" in caplog.text


def test_clamped_percentiles_and_p_actual_are_valid(sample_data_app: Path, monkeypatch, caplog) -> None:
    monkeypatch.setattr(data_loader, "get_data_dir", lambda: sample_data_app)

    forecasts = data_loader.load_forecasts()
    percentiles = data_loader.load_percentile_tables()

    assert forecasts.error is None
    assert percentiles.error is None
    assert forecasts.data["p_actual_clamped"].eq(1).any()
    assert {0.0, 1.0}.issubset(set(percentiles.data["p_upper"]))
    assert not caplog.records
