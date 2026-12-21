from __future__ import annotations

import pandas as pd
import pytest

from app import charts
from app.tab1_logic import build_pm_explanation
from app.ui_constants import METHOD_LABELS


@pytest.fixture
def chart_data(sample_data_app):
    return (
        pd.read_parquet(sample_data_app / "cutoffs.parquet"),
        pd.read_parquet(sample_data_app / "forecasts.parquet"),
        pd.read_parquet(sample_data_app / "percentile_tables.parquet"),
    )


def _pm_row(**overrides) -> pd.Series:
    values = {
        "prev_year": 2025,
        "prev_combo": "A00",
        "prev_cutoff": 20.0,
        "prev_scale": 30,
        "prev_dist_id": "synthetic-2025",
        "p_prev": 0.05,
        "year": 2026,
        "combo": "A00",
        "pred": 95.0,
        "cutoff": 25.0,
        "scale": 40,
        "dist_id": "synthetic-2026",
        "p_actual": 0.2,
        "p_actual_clamped": 0,
        "status": "ok",
        "clamped": 0,
        "flag_composite": 0,
    }
    values.update(overrides)
    return pd.Series(values)


def test_cutoff_history_preserves_gaps_styles_and_hover_fields(chart_data) -> None:
    cutoffs, forecasts, _ = chart_data
    cutoffs["formula_change"] = 0

    fig, needs_note = charts.build_cutoff_history_chart(
        cutoffs, forecasts, program_id="synthetic-composite", combo="A00"
    )

    traces = {trace.name: trace for trace in fig.data}
    assert traces["Actual"].visible is True
    assert traces[METHOD_LABELS["B1"]].visible is True
    assert traces[METHOD_LABELS["PM"]].visible is True
    for method in ("B2", "Ridge", "Hybrid"):
        assert traces[METHOD_LABELS[method]].visible == "legendonly"
    for trace in traces.values():
        assert trace.connectgaps is False
    for method in ("Ridge", "Hybrid"):
        trace = traces[METHOD_LABELS[method]]
        year_index = list(trace.x).index(2023)
        assert pd.isna(trace.y[year_index])
        assert trace.line.dash
        assert trace.marker.symbol
    assert "Year" in traces["Actual"].hovertemplate
    assert "scale" in traces[METHOD_LABELS["B1"]].hovertemplate
    assert "Error" in traces[METHOD_LABELS["B1"]].hovertemplate
    assert needs_note is False


@pytest.mark.parametrize("reason", ["scale", "formula"])
def test_cutoff_history_requests_scale_formula_note(chart_data, reason: str) -> None:
    cutoffs, forecasts, _ = chart_data
    if reason == "scale":
        cutoffs.loc[cutoffs["program_id"] == "synthetic-composite", "scale"] = 40
    else:
        cutoffs.loc[
            (cutoffs["program_id"] == "synthetic-composite") & (cutoffs["year"] == 2025),
            "formula_change",
        ] = 1

    _, needs_note = charts.build_cutoff_history_chart(
        cutoffs, forecasts, program_id="synthetic-composite", combo="A00"
    )

    assert needs_note is True


def test_pm_mapping_returns_two_native_scale_figures_and_keeps_top_share(chart_data) -> None:
    _, _, percentiles = chart_data

    figures, error, off_curve = charts.build_pm_mapping_chart(_pm_row(), percentiles)

    assert error is None
    assert off_curve is False
    assert figures is not None
    previous, current = figures
    assert previous.layout.xaxis.title.text == "Score (30-point scale)"
    assert current.layout.xaxis.title.text == "Score (40-point scale)"
    for figure in figures:
        assert figure.layout.yaxis.title.text == "Share of candidates at or above"
        # Zoomed on the cutoff region, never past 100%.
        low, high = figure.layout.yaxis.range
        assert low == 0 and 0 < high <= 1
        assert figure.layout.yaxis.tickformat == ".0%"
        assert figure.layout.legend.orientation == "h"
        assert figure.layout.font.family.startswith("Be Vietnam Pro")
        assert all(trace.hovertemplate for trace in figure.data)
        assert any(shape.y0 == 0.05 and shape.y1 == 0.05 for shape in figure.layout.shapes)
    predicted = next(trace for trace in current.data if trace.name == "PM forecast")
    assert list(predicted.y) == [0.05]
    assert 0.95 not in predicted.y


def test_clamped_actual_is_omitted_and_explained(chart_data) -> None:
    _, _, percentiles = chart_data
    row = _pm_row(p_actual_clamped=1)

    figures, error, _ = charts.build_pm_mapping_chart(row, percentiles)
    explanation = build_pm_explanation(row)

    assert error is None
    assert figures is not None
    assert "Actual cutoff" not in {
        trace.name for figure in figures for trace in figure.data
    }
    assert any("exceeds the distribution max" in note for note in explanation["special_cases"])


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"status": "ok_combo_switch"}, "combination A00"),
        ({"p_actual_clamped": 1}, "exceeds the distribution max"),
        ({"clamped": 1}, "hit the percentile table boundary"),
        ({"flag_composite": 1}, "composite admission score"),
    ],
)
def test_pm_explanation_includes_each_special_case(overrides: dict, expected: str) -> None:
    explanation = build_pm_explanation(_pm_row(**overrides))

    assert "top 5.00%" in explanation["template"]
    assert any(expected in note for note in explanation["special_cases"])


@pytest.mark.parametrize(
    ("overrides", "missing_key"),
    [
        ({"dist_id": "missing-current"}, "2026, dist_id=missing-current"),
        ({"prev_dist_id": "missing-previous"}, "2025, dist_id=missing-previous"),
    ],
)
def test_pm_mapping_returns_diagnostic_for_missing_distribution(
    chart_data, overrides: dict, missing_key: str
) -> None:
    _, _, percentiles = chart_data

    figures, error, off_curve = charts.build_pm_mapping_chart(_pm_row(**overrides), percentiles)

    assert figures is None
    assert error is not None
    assert missing_key in error
    assert off_curve is False


def test_off_curve_warning_does_not_modify_exported_percentile_data(chart_data) -> None:
    _, _, percentiles = chart_data
    original = percentiles.copy(deep=True)
    row = _pm_row(pred=50.0)

    _, error, off_curve = charts.build_pm_mapping_chart(row, percentiles)

    assert error is None
    assert off_curve is True
    pd.testing.assert_frame_equal(percentiles, original)
