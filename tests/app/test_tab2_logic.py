from __future__ import annotations

import pandas as pd
import pytest

from app import charts, tab2_logic
from app.ui_constants import METHOD_LABELS, METRIC_LABELS, METHOD_ORDER


def _result(**overrides) -> dict[str, object]:
    row: dict[str, object] = {
        "analysis": "main",
        "test_set": "RQ1",
        "subset": "all",
        "period": "2023-2026",
        "year": "all",
        "field": "all",
        "method": "B1",
        "metric": "MAE",
        "value": 0.875,
        "ci_lo": None,
        "ci_hi": None,
        "significant": None,
        "n": 144,
    }
    row.update(overrides)
    return row


def test_filter_results_matches_all_six_dimensions() -> None:
    matching_point = _result(method="B1")
    matching_ci = _result(method="PM - B1", metric="diff_MAE", ci_lo=-0.2, ci_hi=0.1)
    mismatches = [
        _result(analysis="sensitivity"),
        _result(test_set="RQ3"),
        _result(subset="drop_flag_cert2"),
        _result(period="2025-2026"),
        _result(year="2025"),
        _result(field="Mathematics"),
    ]
    frame = pd.DataFrame([matching_point, matching_ci, *mismatches])

    filtered = tab2_logic.filter_results(
        frame,
        analysis="main",
        test_set="RQ1",
        subset="all",
        period="2023-2026",
        year="all",
        field="all",
    )

    assert filtered["method"].tolist() == ["B1", "PM - B1"]


def test_rq3_equal_n_is_checked_per_metric() -> None:
    rows = [
        _result(test_set="RQ3", period="2024-2026", method=method, metric=metric, n=count)
        for metric, count in (("MAE", 108), ("within05", 108), ("MAE_p", 106))
        for method in METHOD_ORDER
    ]

    assert tab2_logic.check_rq3_equal_n(pd.DataFrame(rows)) is None


def test_rq3_equal_n_blocks_a_metric_with_unequal_method_counts() -> None:
    rows = [
        _result(
            test_set="RQ3",
            period="2024-2026",
            method=method,
            metric="MAE",
            n=107 if method == "Hybrid" else 108,
        )
        for method in METHOD_ORDER
    ]

    blocker = tab2_logic.check_rq3_equal_n(pd.DataFrame(rows))

    assert blocker is not None
    assert "MAE" in blocker
    assert "Hybrid" in blocker
    assert "107" in blocker and "108" in blocker


def test_rq3_equal_n_blocks_when_a_method_is_missing_for_a_metric() -> None:
    rows = [
        _result(
            test_set="RQ3",
            period="2024-2026",
            method=method,
            metric="MAE_p",
            n=106,
        )
        for method in METHOD_ORDER
        if method != "Hybrid"
    ]

    blocker = tab2_logic.check_rq3_equal_n(pd.DataFrame(rows))

    assert blocker is not None
    assert "MAE_p" in blocker
    assert "Hybrid" in blocker


def test_eval_table_formats_within05_and_keeps_each_metric_n() -> None:
    rows = [
        _result(method="B1", metric="MAE", value=0.875, n=144),
        _result(method="B1", metric="MAE", value=0.875, n=144, ci_lo=0.8, ci_hi=0.95),
        _result(method="B1", metric="within05", value=0.625, n=144),
        _result(method="B1", metric="MAE_p", value=0.6, n=142),
        _result(method="B1", metric="bias", value=-0.125, n=144),
    ]

    table = tab2_logic.build_eval_table(pd.DataFrame(rows), methods=("B1",))

    assert table.loc[0, "MAE"] == "0.875 (n=144)"
    assert table.loc[0, "within05"] == "62.5% (n=144)"
    assert table.loc[0, "MAE_p"] == "0.600 (n=142)"
    assert table.loc[0, "bias"] == "−0.125 (n=144)"


def test_rq_conclusion_includes_test_set_sample_size_and_stored_ci() -> None:
    rows = pd.DataFrame([
        _result(method="B1", value=0.875),
        _result(method="B2", value=0.833),
        _result(method="PM", value=0.814),
        _result(method="PM - B1", metric="diff_MAE", value=-0.06,
                ci_lo=-0.166, ci_hi=0.046),
        _result(method="PM - B2", metric="diff_MAE", value=-0.019,
                ci_lo=-0.133, ci_hi=0.096),
    ])

    conclusion = tab2_logic.build_rq_conclusion(rows, test_set="RQ1")

    assert "RQ1 (2023-2026; n=144)" in conclusion
    assert "Percentile mapping (PM)" in conclusion
    assert "0.814" in conclusion
    assert "not shown to be more accurate" in conclusion


def test_rq2_highest_mae_returns_stored_group_and_its_n() -> None:
    rows = pd.DataFrame([
        {"year": 2024, "method": "B1", "MAE": 0.9, "n": 40, "ci_lo": None},
        {"year": 2025, "method": "PM", "MAE": 1.0, "n": 36, "ci_lo": None},
        {"year": 2025, "method": "PM-B1", "MAE": 0.8, "n": 36, "ci_lo": 0.2},
    ])

    highest = tab2_logic.rq2_highest_mae(rows, group_columns=("year",))

    assert highest[["year", "method", "n"]].values.tolist() == [[2025, "PM", 36]]


def test_extract_diff_ci_keeps_only_main_and_university_sensitivity_intervals() -> None:
    rows = [
        _result(metric="diff_MAE", method="Ridge - Hybrid", ci_lo=0.001, ci_hi=0.233),
        _result(
            analysis="sensitivity",
            subset="cluster_university",
            metric="diff_MAE",
            method="Ridge - Hybrid",
            ci_lo=-0.05,
            ci_hi=0.263,
        ),
        _result(metric="diff_MAE", ci_lo=None, ci_hi=None),
        _result(metric="MAE", ci_lo=-0.1, ci_hi=0.1),
        _result(analysis="descriptive", metric="diff_MAE", ci_lo=-0.1, ci_hi=0.1),
    ]

    intervals = tab2_logic.extract_diff_ci(pd.DataFrame(rows))

    assert intervals[["analysis", "subset"]].values.tolist() == [
        ["main", "all"],
        ["sensitivity", "cluster_university"],
    ]


def test_forest_plot_shows_confidence_intervals_and_significance_markers() -> None:
    main = pd.DataFrame(
        [
            {"method": "Ridge - Hybrid", "value": 0.12, "ci_lo": 0.01, "ci_hi": 0.23,
             "significant": 1},
            {"method": "PM - B1", "value": -0.06, "ci_lo": -0.17, "ci_hi": 0.05,
             "significant": 0},
        ]
    )
    sensitivity = pd.DataFrame(
        [
            {"method": "Ridge - Hybrid", "value": 0.10, "ci_lo": -0.05, "ci_hi": 0.26,
             "significant": 0},
        ]
    )

    figure = charts.build_forest_plot(main, sensitivity)

    assert len(figure.data) == 4
    assert list(figure.data[0].y) == ["Ridge − Hybrid"]
    significant = next(trace for trace in figure.data if trace.name == "Program cluster: significant")
    not_significant = next(
        trace for trace in figure.data if trace.name == "Program cluster: not significant"
    )
    assert significant.marker.symbol != not_significant.marker.symbol
    assert significant.marker.color != not_significant.marker.color
    assert list(significant.error_x.array) == pytest.approx([0.11])
    assert list(significant.error_x.arrayminus) == pytest.approx([0.11])
    assert any(shape.x0 == 0 and shape.x1 == 0 for shape in figure.layout.shapes)
    assert "Resampling universities" in figure.layout.annotations[1].text


def test_rq2_mae_lines_keep_point_estimates_and_add_only_yearly_ml_rows() -> None:
    mae_rows = [
        {"year": year, "method": method, "MAE": 0.7, "ci_lo": None, "ci_hi": None}
        for year in range(2023, 2027)
        for method in ("B1", "PM")
    ]
    mae_rows.extend(
        [
            {"year": 2023, "method": "B1", "MAE": 99.0, "ci_lo": 98.0, "ci_hi": 100.0},
            {"year": 2022, "method": "B1", "MAE": 0.5, "ci_lo": None, "ci_hi": None},
            {"year": 2027, "method": "PM", "MAE": 0.5, "ci_lo": None, "ci_hi": None},
            {"year": 2025, "method": "PM-B1", "MAE": -0.1, "ci_lo": -0.2, "ci_hi": 0.1},
        ]
    )
    result_rows = [
        _result(
            test_set="RQ3",
            period="2024-2026",
            year=str(year),
            method=method,
            metric="MAE",
            value=0.9,
        )
        for year in (2024, 2025, 2026)
        for method in ("Ridge", "Hybrid")
    ]
    result_rows.extend(
        [
            _result(test_set="RQ1", period="2023-2026", year="2025", method="Ridge"),
            _result(
                test_set="RQ3",
                period="2024-2026",
                year="all",
                method="Ridge",
                metric="MAE",
                value=0.9,
            ),
            _result(
                test_set="RQ3",
                period="2024-2026",
                year="2025",
                method="Hybrid",
                metric="MAE",
                value=0.9,
                ci_lo=0.8,
                ci_hi=1.0,
            ),
        ]
    )

    lines = tab2_logic.rq2_mae_lines(
        pd.DataFrame(mae_rows), pd.DataFrame(result_rows), include_ml=True
    )

    assert set(lines["method"]) == {"B1", "PM", "Ridge", "Hybrid"}
    assert set(lines.loc[lines["method"].isin(("B1", "PM")), "year"]) == {
        2023, 2024, 2025, 2026,
    }
    assert set(lines.loc[lines["method"].isin(("Ridge", "Hybrid")), "year"]) == {
        2024, 2025, 2026,
    }
    assert "ci_lo" not in lines.columns and "ci_hi" not in lines.columns


def test_rq2_mae_diff_keeps_only_pm_b1_rows_with_both_bounds() -> None:
    frame = pd.DataFrame(
        [
            {"year": 2023, "method": "PM-B1", "MAE": -0.1, "ci_lo": -0.2, "ci_hi": 0.0},
            {"year": 2024, "method": "PM-B1", "MAE": -0.1, "ci_lo": None, "ci_hi": 0.0},
            {"year": 2024, "method": "B1", "MAE": 0.7, "ci_lo": 0.6, "ci_hi": 0.8},
        ]
    )

    diff = tab2_logic.rq2_mae_diff(frame)

    assert diff[["year", "method"]].values.tolist() == [[2023, "PM-B1"]]


def test_rq2_slopes_only_marks_full_2025_sample_with_sufficient_range() -> None:
    frame = pd.DataFrame(
        [
            {"sample": "all", "method": "B1", "year": 2025, "n_groups": 4,
             "x_range": 0.05, "slope": 1.0, "intercept": 0.0},
            {"sample": "2025_drop_B00", "method": "B1", "year": 2025, "n_groups": 3,
             "x_range": 0.2, "slope": 2.0, "intercept": 0.0},
            {"sample": "all", "method": "PM", "year": 2025, "n_groups": 4,
             "x_range": 0.049, "slope": 1.0, "intercept": 0.0},
            {"sample": "all", "method": "PM", "year": 2024, "n_groups": 4,
             "x_range": 0.2, "slope": 1.0, "intercept": 0.0},
            {"sample": "all", "method": "PM", "year": 2025, "n_groups": 3,
             "x_range": 0.2, "slope": 1.0, "intercept": 0.0},
        ]
    )

    slopes = tab2_logic.rq2_slopes(frame)

    assert slopes["interpretable"].tolist() == [True, False, False, False, False]


def _rq2_combo_points() -> pd.DataFrame:
    records = []
    for year in range(2023, 2027):
        for index, combo in enumerate(("A00", "B00", "C00", "D01")):
            x_value = (0.3, 0.05, 0.7, 0.9)[index]
            for method in ("B1", "PM"):
                records.append({
                    "year": year,
                    "combo_group": combo,
                    "method": method,
                    "n": 10 + index * 10,
                    "abs_dlogN": x_value,
                    "MAE": 0.4 + index / 10,
                })
    return pd.DataFrame(records)


def _rq2_slopes() -> pd.DataFrame:
    records = [
        {"sample": "all", "method": method, "year": year, "n_groups": 4,
         "x_range": 0.85, "slope": 2.0, "intercept": 1.0, "interpretable": year == 2025}
        for year in range(2023, 2027)
        for method in ("B1", "PM")
    ]
    records.append({
        "sample": "2025_drop_B00", "method": "B1", "year": 2025, "n_groups": 3,
        "x_range": 0.6, "slope": 3.0, "intercept": 0.5, "interpretable": False,
    })
    return pd.DataFrame(records)


def test_rq2_mae_chart_has_point_only_lines_and_ci_difference_panel() -> None:
    lines = pd.DataFrame(
        [
            {"year": 2023, "method": "B1", "MAE": 0.7},
            {"year": 2023, "method": "PM", "MAE": 0.6},
            {"year": 2024, "method": "Ridge", "MAE": 0.9},
        ]
    )
    differences = pd.DataFrame(
        [
            {"year": 2023, "method": "PM-B1", "MAE": -0.1,
             "ci_lo": -0.2, "ci_hi": 0.0},
        ]
    )

    figure = charts.build_rq2_mae_chart(lines, differences)

    assert len(figure.data) == 4
    top_traces = [trace for trace in figure.data if trace.yaxis == "y"]
    assert {trace.name for trace in top_traces} == {
        METHOD_LABELS["B1"], METHOD_LABELS["PM"], METHOD_LABELS["Ridge"],
    }
    assert all(trace.error_y.array is None for trace in top_traces)
    diff_trace = next(trace for trace in figure.data if trace.name == "PM − B1")
    assert list(diff_trace.error_y.array) == pytest.approx([0.1])
    assert list(diff_trace.error_y.arrayminus) == pytest.approx([0.1])
    assert diff_trace.customdata[0][2] == "−0.100"
    assert figure.layout.yaxis.title.text == METRIC_LABELS["MAE"]
    assert figure.layout.xaxis2.title.text == "Admission year"
    assert figure.layout.annotations[0].text == (
        f"{METRIC_LABELS['MAE']} by admission year"
    )
    assert any(shape.y0 == 0 and shape.y1 == 0 for shape in figure.layout.shapes)


def test_rq2_combo_scatter_uses_exported_slopes_n_sizes_and_optional_rows() -> None:
    combo_points = _rq2_combo_points()
    slopes = _rq2_slopes()
    rows = pd.DataFrame(
        [
            {"year": 2025, "method": "B1", "combo_group": "A00",
             "abs_dlogN": 0.4, "abs_err": 0.75},
        ]
    )

    figure = charts.build_rq2_combo_scatter(combo_points, slopes)
    visible_rows = charts.build_rq2_combo_scatter(
        combo_points, slopes, rows, show_rows=True
    )

    assert len(figure.layout.annotations) == 4
    assert figure.layout.yaxis.title.text == METRIC_LABELS["MAE"]
    b1_points = next(
        trace for trace in figure.data
        if trace.name == METHOD_LABELS["B1"] and trace.mode == "markers"
    )
    assert len(b1_points.x) == 4
    assert list(b1_points.marker.size) == pytest.approx([2.5 * (10 + i * 10) ** 0.5 for i in range(4)])
    main_line = next(
        trace for trace in figure.data
        if trace.name == f"2025 {METHOD_LABELS['B1']} regression (all, interpretable)"
    )
    assert list(main_line.x) == pytest.approx([0.05, 0.9])
    assert list(main_line.y) == pytest.approx([1.1, 2.8])
    dropped_line = next(
        trace for trace in figure.data
        if trace.name == f"2025 {METHOD_LABELS['B1']} regression (2025_drop_B00, descriptive)"
    )
    assert list(dropped_line.x) == pytest.approx([0.3, 0.9])
    assert not any(trace.name.startswith("Row-level") for trace in figure.data)
    row_trace = next(
        trace for trace in visible_rows.data
        if trace.name == f"Row-level {METHOD_LABELS['B1']}"
    )
    assert list(row_trace.y) == [0.75]
    assert row_trace.marker.opacity < 1


def test_rq2_combo_stats_preserves_exported_distribution_rows() -> None:
    stats = pd.DataFrame(
        [
            {"year": 2021, "dist_id": "first", "combo": "A00", "scale": 30,
             "N": 100, "mean_30": 15.0},
            {"year": 2021, "dist_id": "second", "combo": "A00", "scale": 40,
             "N": 120, "mean_30": 16.0},
        ]
    )

    figure = charts.build_rq2_combo_stats_chart(stats)

    volume = next(trace for trace in figure.data if trace.name == "A00 · candidate count")
    mean = next(trace for trace in figure.data if trace.name == "A00 · mean score")
    assert list(volume.x) == [2021, 2021]
    assert list(volume.y) == [100, 120]
    assert list(mean.y) == [15.0, 16.0]
