from __future__ import annotations

from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from app import data_loader
from app.ui_constants import DISCLAIMER_TEXT, METHOD_LABELS, METRIC_LABELS


APP_PATH = Path(__file__).resolve().parents[2] / "app" / "webapp.py"


def _run_app(data_dir: Path, monkeypatch) -> AppTest:
    monkeypatch.setattr(data_loader, "get_data_dir", lambda: data_dir)
    return AppTest.from_file(str(APP_PATH)).run(timeout=30)


def _rewrite_without_column(path: Path, column: str) -> None:
    frame = pd.read_csv(path, encoding="utf-8-sig")
    frame.drop(columns=column).to_csv(path, index=False, encoding="utf-8-sig")


def test_tab2_renders_full_synthetic_data(sample_data_app: Path, monkeypatch) -> None:
    app = _run_app(sample_data_app, monkeypatch)

    assert not app.exception
    assert any(DISCLAIMER_TEXT in item.value for item in app.info)
    assert [item.label for item in app.get("tab")] == [
        "Program explorer", "Overall results", "About",
    ]
    assert any("About UniPath Vietnam" in item.value for item in app.subheader)
    assert any("Technical notes" in item.value for item in app.subheader)
    assert any("Export coverage: 7 programs · 7 universities · 1 fields" in item.value
               for item in app.caption)
    assert any("RQ1 (2023-2026; n=144)" in item.value for item in app.info)
    assert any("Highest yearly MAE" in item.value and "n=" in item.value for item in app.caption)
    assert not any(
        item.value.startswith(("F6 —", "F7 —")) for item in app.subheader
    )
    assert not any(item.label.startswith("F7.3 —") for item in app.expander)
    assert len(app.get("plotly_chart")) >= 5
    assert not app.error


def test_evaluation_table_uses_plain_english_method_and_metric_labels(
    sample_data_app: Path, monkeypatch
) -> None:
    app = _run_app(sample_data_app, monkeypatch)
    tables = [element.value for element in app.get("dataframe")]

    assert any(
        "Method" in table.columns
        and METRIC_LABELS["MAE"] in table.columns
        and METHOD_LABELS["B1"] in table["Method"].values
        for table in tables
    )


def test_rq3_conclusion_and_comparison_caveats_are_visible(
    sample_data_app: Path, monkeypatch
) -> None:
    app = _run_app(sample_data_app, monkeypatch)
    view = next(item for item in app.selectbox if item.label == "Evaluation view")
    view.select("RQ3")
    app.run(timeout=30)

    info_text = "\n".join(item.value for item in app.info)
    assert "RQ3 (2024-2026; n=108)" in info_text
    assert "Do not compare MAE directly across RQ1" in info_text
    assert "Ridge − Hybrid is significant" in info_text


def test_missing_results_file_shows_named_error_without_traceback(
    sample_data_app: Path, monkeypatch
) -> None:
    (sample_data_app / "results.csv").unlink()

    app = _run_app(sample_data_app, monkeypatch)

    assert not app.exception
    assert any("data/app/results.csv" in item.value for item in app.error)
    assert len(app.get("plotly_chart")) >= 3


def test_missing_rq2_rows_file_shows_named_error_and_keeps_other_views(
    sample_data_app: Path, monkeypatch
) -> None:
    (sample_data_app / "rq2_rows.csv").unlink()

    app = _run_app(sample_data_app, monkeypatch)

    assert not app.exception
    assert any("data/app/rq2_rows.csv" in item.value for item in app.error)
    assert len(app.get("plotly_chart")) >= 5


def test_missing_results_column_shows_named_error_without_traceback(
    sample_data_app: Path, monkeypatch
) -> None:
    _rewrite_without_column(sample_data_app / "results.csv", "metric")

    app = _run_app(sample_data_app, monkeypatch)

    assert not app.exception
    assert any("results.csv" in item.value and "metric" in item.value for item in app.error)


def test_missing_rq2_column_shows_named_error_without_traceback(
    sample_data_app: Path, monkeypatch
) -> None:
    _rewrite_without_column(sample_data_app / "rq2_by_combo.csv", "abs_dlogN")

    app = _run_app(sample_data_app, monkeypatch)

    assert not app.exception
    assert any(
        "rq2_by_combo.csv" in item.value and "abs_dlogN" in item.value
        for item in app.error
    )


def test_empty_rq1_period_renders_an_explicit_empty_state(
    sample_data_app: Path, monkeypatch
) -> None:
    app = _run_app(sample_data_app, monkeypatch)
    period = next(item for item in app.selectbox if item.label == "RQ1 test period")
    period.select("2025-2026")
    app.run(timeout=30)

    assert not app.exception
    assert any(
        "No evaluation results for RQ1, period 2025-2026." in item.value
        for item in app.info
    )


def test_unequal_rq3_sample_sizes_block_only_rq3(
    sample_data_app: Path, monkeypatch
) -> None:
    for filename in ("results.csv", "rq3_summary.csv"):
        path = sample_data_app / filename
        frame = pd.read_csv(path, encoding="utf-8-sig", dtype={"year": str})
        hybrid_mae = (
            frame["test_set"].eq("RQ3")
            & frame["analysis"].eq("main")
            & frame["subset"].eq("all")
            & frame["period"].eq("2024-2026")
            & frame["year"].eq("all")
            & frame["field"].eq("all")
            & frame["method"].eq("Hybrid")
            & frame["metric"].eq("MAE")
            & frame["ci_lo"].isna()
        )
        frame.loc[hybrid_mae, "n"] = 107
        frame.to_csv(path, index=False, encoding="utf-8-sig")

    app = _run_app(sample_data_app, monkeypatch)
    assert not app.exception
    assert len(app.get("plotly_chart")) >= 5

    view = next(item for item in app.selectbox if item.label == "Evaluation view")
    view.select("RQ3")
    app.run(timeout=30)

    assert not app.exception
    assert any(
        "RQ3 rendering blocked" in item.value and "MAE" in item.value
        for item in app.error
    )
    assert any("Do not compare MAE directly across RQ1" in item.value for item in app.info)
    assert len(app.get("plotly_chart")) >= 3
