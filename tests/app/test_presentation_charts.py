"""Charts added for the research-presentation layout, checked on the real export."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from app import charts, data_loader, tab1

REAL_DATA = Path(__file__).resolve().parents[2] / "data" / "app"


@pytest.fixture
def real(monkeypatch):
    if not (REAL_DATA / "forecasts.parquet").exists():
        pytest.skip("real export not available")
    monkeypatch.setattr(data_loader, "get_data_dir", lambda: REAL_DATA)
    return data_loader


def test_pm_story_chart_puts_both_years_on_one_axis(real) -> None:
    forecasts = real.load_forecasts().data
    percentiles = real.load_percentile_tables().data
    row = real.pm_row(forecasts, 2026, "BKHN_ME2", "A00")
    figure = charts.build_pm_story_chart(row, percentiles)
    names = [trace.name for trace in figure.data]
    assert names[:2] == ["2025 candidates", "2026 candidates"]
    forecast = next(trace for trace in figure.data if trace.name == "PM forecast")
    assert forecast.x[0] == pytest.approx(float(row["pred"]))
    assert forecast.y[0] == pytest.approx(float(row["p_prev"]))


def test_methods_dot_chart_has_one_dot_per_method(real) -> None:
    forecasts = real.load_forecasts().data
    rows = forecasts.loc[forecasts["program_id"].eq("BKHN_ME2") & forecasts["year"].eq(2026)
                         & forecasts["combo"].eq("A00")]
    figure = charts.build_methods_dot_chart(rows)
    assert len(figure.data[0].x) == 5


def test_stability_chart_uses_the_stored_terciles(real) -> None:
    stability = real.load_rq1_stability().data
    figure = charts.build_stability_chart(stability)
    pm = next(trace for trace in figure.data if "PM" in trace.name)
    stored = stability.loc[stability["grouping"].eq("tercile"), "PM"].tolist()
    assert list(pm.y) == pytest.approx(stored)


def test_distribution_overlay_shares_sum_to_one(real) -> None:
    percentiles = real.load_percentile_tables().data
    stats = real.load_rq2_bundle()["combo_stats"].data
    figure = charts.build_distribution_overlay(percentiles, stats, "B00")
    assert len(figure.data) == 2
    for trace in figure.data:
        assert sum(trace.y) == pytest.approx(1.0, abs=1e-6)


def test_coef_chart_labels_features_in_plain_words(real) -> None:
    coefficients = real.load_rq3_bundle()["coef_importance"].data
    figure = charts.build_coef_chart(coefficients)
    assert "Last year's cutoff" in list(figure.data[0].y)


def test_mae_bars_highlight_pm() -> None:
    points = pd.DataFrame({
        "method": ["B1", "B2", "PM"], "metric": ["MAE"] * 3, "value": [0.9, 0.8, 0.7],
    })
    figure = charts.build_mae_bars(points, ("B1", "B2", "PM"))
    colors = dict(zip(figure.data[0].y, figure.data[0].marker.color))
    assert colors["Percentile mapping (PM)"] != colors["Baseline 1 (B1)"]


def test_combination_note_lists_shared_and_separate_cutoffs() -> None:
    cutoffs = pd.DataFrame({
        "program_id": ["p"], "year": [2025], "combos": ["A00|A01"], "combo_main": ["A00"],
    })
    combos = [{"combo": "A00", "is_main": 1}, {"combo": "B08", "is_main": 0}]
    note = tab1._combination_note(cutoffs, "p", 2025, "A00", combos)
    assert "A01 share the same cutoff" in note
    assert "B08 also has a separate cutoff this year" in note
