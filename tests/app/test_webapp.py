from __future__ import annotations

import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

from app import data_loader
from app.about_content import PROJECT_OVERVIEW
from app.ui_constants import DISCLAIMER_TEXT


APP_PATH = Path(__file__).resolve().parents[2] / "app" / "webapp.py"


def _run_app(data_dir: Path, monkeypatch) -> AppTest:
    monkeypatch.setattr(data_loader, "get_data_dir", lambda: data_dir)
    return AppTest.from_file(str(APP_PATH)).run(timeout=15)


def test_webapp_renders_shell_and_loaded_data(sample_data_app: Path, monkeypatch) -> None:
    app = _run_app(sample_data_app, monkeypatch)

    assert not app.exception
    assert any(DISCLAIMER_TEXT in item.value for item in app.caption)
    assert [tab.label for tab in app.tabs] == [
        "Overview", "Explore a program", "Results", "RQ1: PM vs past cutoffs",
        "RQ2: The 2025 reform", "RQ3: Machine learning", "Method & notes",
    ]
    assert any(
        "Snapshot commit:" in item.value
        and "synthetic" in item.value
        and "Exported: Jan 01, 2026 00:00 UTC" in item.value
        for item in app.caption
    )
    selectbox_labels = [item.label for item in app.selectbox]
    assert selectbox_labels[:3] == ["University", "Program", "Admission year"]
    assert "Test years" in [item.label for item in app.button_group]
    assert app.toggle(key="view_technical").value is False
    assert len(app.get("plotly_chart")) >= 2
    assert not app.error


def test_webapp_coverage_caption_counts_distinct_programs_and_universities(
    sample_data_app: Path, monkeypatch
) -> None:
    app = _run_app(sample_data_app, monkeypatch)

    assert any("Backtest on 7 programs at 7 universities" in item.value for item in app.markdown)


def test_webapp_handles_missing_data_without_crashing(tmp_path: Path, monkeypatch) -> None:
    missing_dir = tmp_path / "missing" / "data" / "app"
    app = _run_app(missing_dir, monkeypatch)

    assert not app.exception
    assert any(DISCLAIMER_TEXT in item.value for item in app.caption)
    errors = [item.value for item in app.error]
    assert any("Metadata unavailable" in item.value for item in app.caption)
    assert any("forecasts.parquet" in error for error in errors)
    assert any("cutoffs.parquet" in error for error in errors)
    assert any("results.csv" in error for error in errors)
    assert [tab.label for tab in app.tabs] == [
        "Overview", "Explore a program", "Results", "RQ1: PM vs past cutoffs",
        "RQ2: The 2025 reform", "RQ3: Machine learning", "Method & notes",
    ]
    assert not any("Backtest on" in item.value for item in app.markdown)


def test_project_overview_does_not_hard_code_project_coverage_counts() -> None:
    assert "36 programs" not in PROJECT_OVERVIEW
    assert "12 universities" not in PROJECT_OVERVIEW


def test_webapp_preserves_unparseable_exported_at(
    sample_data_app: Path, monkeypatch
) -> None:
    metadata_path = sample_data_app / "metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    metadata["exported_at"] = "not-a-timestamp"
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")

    app = _run_app(sample_data_app, monkeypatch)

    assert not app.exception
    assert any("Exported: not-a-timestamp" in item.value for item in app.caption)
