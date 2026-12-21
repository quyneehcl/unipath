from __future__ import annotations

from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from app import data_loader
from app.ui_constants import DISCLAIMER_TEXT, METHOD_LABELS, METRIC_LABELS


APP_PATH = Path(__file__).resolve().parents[2] / "app" / "webapp.py"


def _run_app(data_dir: Path, monkeypatch, *, technical: bool = False) -> AppTest:
    monkeypatch.setattr(data_loader, "get_data_dir", lambda: data_dir)
    app = AppTest.from_file(str(APP_PATH)).run(timeout=30)
    if technical:
        app.toggle(key="view_technical").set_value(True)
        app.run(timeout=30)
    return app


def _rewrite_without_column(path: Path, column: str) -> None:
    frame = pd.read_csv(path, encoding="utf-8-sig")
    frame.drop(columns=column).to_csv(path, index=False, encoding="utf-8-sig")


def test_tab2_renders_full_synthetic_data(sample_data_app: Path, monkeypatch) -> None:
    app = _run_app(sample_data_app, monkeypatch)

    assert not app.exception
    assert any(DISCLAIMER_TEXT in item.value for item in app.caption)
    assert [item.label for item in app.get("tab")] == [
        "Overview", "Explore a program", "Results", "RQ1: PM vs past cutoffs",
        "RQ2: The 2025 reform", "RQ3: Machine learning", "Method & notes",
    ]
    assert any("About UniPath Vietnam" in item.value for item in app.subheader)
    assert any("Technical notes" in item.value for item in app.markdown)
    assert any("Export coverage: 7 programs, 7 universities, 1 fields" in item.value
               for item in app.caption)
    assert any("RQ1 (2023-2026; n=144)" in item.value for item in app.markdown)
    assert any("Errors jumped in 2025" in item.value for item in app.markdown)
    assert len(app.get("plotly_chart")) >= 5
    assert not app.error


def test_simple_view_hides_tables_and_technical_view_shows_them(
    sample_data_app: Path, monkeypatch
) -> None:
    simple = _run_app(sample_data_app, monkeypatch)
    assert "Robustness checks" not in [item.label for item in simple.expander]

    technical = _run_app(sample_data_app, monkeypatch, technical=True)
    labels = [item.label for item in technical.expander]
    assert "Robustness checks" in labels
    assert "Subgroups (descriptive only)" in labels
    assert not technical.exception


def test_evaluation_table_uses_plain_english_method_and_metric_labels(
    sample_data_app: Path, monkeypatch
) -> None:
    app = _run_app(sample_data_app, monkeypatch, technical=True)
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

    markdown_text = "\n".join(item.value for item in app.markdown)
    caption_text = "\n".join(item.value for item in app.caption)
    assert "RQ3 (2024-2026; n=108)" in markdown_text
    assert "Do not compare MAE directly across RQ1" in caption_text
    assert "Ridge − Hybrid is significant" in caption_text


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
    period = next(item for item in app.button_group if item.label == "Test years")
    period.set_value("2025-2026")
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

    assert not app.exception
    assert any(
        "RQ3 rendering blocked" in item.value and "MAE" in item.value
        for item in app.error
    )
    assert any("Do not compare MAE directly across RQ1" in item.value for item in app.caption)
    assert len(app.get("plotly_chart")) >= 3
