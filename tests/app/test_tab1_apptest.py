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
    assert len(app.get("plotly_chart")) >= 3
    assert not app.error


def test_closest_method_label_is_limited_to_this_row_and_hindsight(
    sample_data_app: Path, monkeypatch
) -> None:
    app = _run_app(sample_data_app, monkeypatch)
    methods = app.dataframe[0].value["Method"].tolist()

    assert any("★ Closest on this row" in method for method in methods)
    assert any("in hindsight, this row only" in item.value for item in app.caption)


def test_backtest_summary_shows_context_conclusion_and_four_kpis(
    sample_data_app: Path, monkeypatch
) -> None:
    app = _run_app(sample_data_app, monkeypatch)

    assert [
        item.label for item in app.metric[:4]
    ] == [
        "Actual cutoff (30-point scale)",
        "PM forecast (30-point scale)",
        "PM error (30-point scale)",
        "Closest in hindsight",
    ]
    assert app.metric[0].value == "20.00"
    assert app.metric[1].value == "20.00"
    assert app.metric[2].value == "0.00"
    assert "Baseline 1 (B1)" in app.metric[3].value
    assert "Hybrid model" in app.metric[3].value

    context = next(item.value for item in app.caption if "Synthetic University 1" in item.value)
    assert context == (
        "Synthetic University 1 · Synthetic Program 1 · "
        "A00 (Mathematics, Physics, Chemistry) · 2026"
    )
    conclusion = next(item.value.strip("*") for item in app.markdown if "PM forecast" in item.value)
    assert conclusion == "PM forecast 20.00 matches the actual cutoff 20.00."


def test_backtest_summary_uses_na_when_no_forecasts_are_available(
    sample_data_app: Path, monkeypatch
) -> None:
    path = sample_data_app / "forecasts.parquet"
    forecasts = pd.read_parquet(path)
    forecasts.loc[forecasts["program_id"] == "synthetic-actual-clamped", "pred"] = None
    forecasts.to_parquet(path, index=False)
    app = _run_app(sample_data_app, monkeypatch)
    app.selectbox[0].select("Synthetic University 2")
    app.run(timeout=15)

    assert app.metric[1].value == "N/A"
    assert app.metric[2].value == "N/A"
    assert app.metric[3].value == "N/A"


def test_detail_expanders_render_in_order_without_copy_summary(
    sample_data_app: Path, monkeypatch
) -> None:
    app = _run_app(sample_data_app, monkeypatch)

    expander_labels = [item.label for item in app.expander]
    assert "All five methods" in expander_labels
    assert "How percentile mapping got this number" in expander_labels
    assert expander_labels.index("All five methods") < expander_labels.index(
        "How percentile mapping got this number"
    )
    assert not app.code
    assert "Copy summary" not in [item.value for item in app.subheader]
    assert "Availability reason" not in app.dataframe[0].value.columns


def test_methods_table_shows_availability_reason_when_forecast_is_missing(
    sample_data_app: Path, monkeypatch
) -> None:
    path = sample_data_app / "forecasts.parquet"
    forecasts = pd.read_parquet(path)
    missing_pm = (
        forecasts["program_id"].eq("synthetic-composite")
        & forecasts["method"].eq("PM")
    )
    forecasts.loc[missing_pm, "pred"] = None
    forecasts.to_parquet(path, index=False)
    app = _run_app(sample_data_app, monkeypatch)
    app.selectbox[0].select("Synthetic University 1")
    app.run(timeout=15)

    methods = app.dataframe[0].value
    pm_forecast = methods.loc[
        methods["Method"] == "Percentile mapping (PM)", "Forecast (original scale)"
    ].iloc[0]
    assert pm_forecast == "N/A"
    assert "Availability reason" in methods.columns


def test_missing_pm_forecast_shows_chart_empty_state(
    sample_data_app: Path, monkeypatch
) -> None:
    monkeypatch.setattr(data_loader, "pm_row", lambda *_args, **_kwargs: None)
    app = _run_app(sample_data_app, monkeypatch)
    next(item for item in app.selectbox if item.label == "University").select(
        "Synthetic University 1"
    )
    app.run(timeout=15)

    assert any(
        "No PM forecast is available for this selection." in item.value
        for item in app.info
    )


def test_alternate_combination_has_explanatory_help(
    sample_data_app: Path, monkeypatch
) -> None:
    app = _run_app(sample_data_app, monkeypatch)
    university = next(item for item in app.selectbox if item.label == "University")
    university.select("Synthetic University 7")
    app.run(timeout=30)

    combination = next(item for item in app.selectbox if item.label == "Combination")

    assert combination.help.endswith("This is an alternate combination for this program.")


def test_reset_filters_returns_to_default_selection(
    sample_data_app: Path, monkeypatch
) -> None:
    app = _run_app(sample_data_app, monkeypatch)
    university = next(item for item in app.selectbox if item.label == "University")
    university.select("Synthetic University 7")
    app.run(timeout=30)
    next(item for item in app.button if item.label == "Reset filters").click()
    app.run(timeout=30)

    assert next(item for item in app.selectbox if item.label == "University").value == (
        "Synthetic University 1"
    )


def test_simultaneous_row_warnings_render_in_one_neutral_panel(
    sample_data_app: Path, monkeypatch
) -> None:
    app = _run_app(sample_data_app, monkeypatch)
    app.selectbox[0].select("Synthetic University 7")
    app.run()

    panel = next(item.value for item in app.info if "Why this row is different" in item.value)

    assert "**Note**" in panel
    assert "alternate combination's cutoff" in panel
    assert not any("alternate combination's cutoff" in item.value for item in app.warning)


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
