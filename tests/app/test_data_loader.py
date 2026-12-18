from __future__ import annotations

import ast
import json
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
