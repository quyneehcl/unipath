from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from app import data_loader
from app.ui_constants import DISCLAIMER_TEXT


APP_PATH = Path(__file__).resolve().parents[2] / "app" / "webapp.py"


def _run_app(data_dir: Path, monkeypatch) -> AppTest:
    monkeypatch.setattr(data_loader, "get_data_dir", lambda: data_dir)
    return AppTest.from_file(str(APP_PATH)).run(timeout=15)


def test_app_runs_and_renders_tab1_filters_and_charts(sample_data_app: Path, monkeypatch) -> None:
    app = _run_app(sample_data_app, monkeypatch)

    assert not app.exception
    assert any(DISCLAIMER_TEXT in item.value for item in app.info)
    assert [item.label for item in app.selectbox][:4] == [
        "University", "Program", "Combination", "Admission year",
    ]
    assert len(app.get("plotly_chart")) >= 2
    assert not app.error


def test_alternate_combination_has_explanatory_help(
    sample_data_app: Path, monkeypatch
) -> None:
    app = _run_app(sample_data_app, monkeypatch)
    university = next(item for item in app.selectbox if item.label == "University")
    university.select("Synthetic University 7")
    app.run(timeout=30)

    combination = next(item for item in app.selectbox if item.label == "Combination")

    assert combination.help.endswith("This is an alternate combination for this program.")


def test_missing_forecast_file_shows_error_without_app_exception(
    tmp_path: Path, monkeypatch
) -> None:
    missing_dir = tmp_path / "missing" / "data" / "app"
    app = _run_app(missing_dir, monkeypatch)

    assert not app.exception
    assert any("forecasts.parquet" in item.value for item in app.error)
    assert any(DISCLAIMER_TEXT in item.value for item in app.info)


def test_missing_forecast_column_shows_file_and_column_error(
    sample_data_app: Path, monkeypatch
) -> None:
    path = sample_data_app / "forecasts.parquet"
    pd.read_parquet(path).drop(columns=["abs_err_30"]).to_parquet(path, index=False)

    app = _run_app(sample_data_app, monkeypatch)

    assert not app.exception
    assert any(
        "forecasts.parquet" in item.value and "abs_err_30" in item.value
        for item in app.error
    )


def test_empty_forecasts_show_empty_state_without_exception(
    sample_data_app: Path, monkeypatch
) -> None:
    path = sample_data_app / "forecasts.parquet"
    empty_forecasts = pd.read_parquet(path).iloc[0:0]
    empty_forecasts.to_parquet(path, index=False)
    metadata_path = sample_data_app / "metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    metadata["n_rows"]["forecasts.parquet"] = 0
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")

    app = _run_app(sample_data_app, monkeypatch)

    assert not app.exception
    assert any("No matching programs" in item.value for item in app.info)
    assert any("No complete main forecast row" in item.value for item in app.info)


def test_changing_university_updates_cascaded_program_options(
    sample_data_app: Path, monkeypatch
) -> None:
    app = _run_app(sample_data_app, monkeypatch)
    app.selectbox[0].select("Synthetic University 2")
    app.run()

    assert not app.exception
    assert app.selectbox[0].value == "Synthetic University 2"
    assert app.selectbox[1].options == ["Synthetic Program 2"]
    assert app.selectbox[1].value == "synthetic-actual-clamped"
