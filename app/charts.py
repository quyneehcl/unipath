"""Plotly chart builders for the Streamlit frontend."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

try:
    from app import data_loader
    from app.ui_constants import (
        METHOD_LABELS,
        METHOD_ORDER,
        METRIC_LABELS,
        SERIES_COLORS,
        SERIES_STYLES,
        combo_label,
        format_number,
        method_label,
    )
except ModuleNotFoundError:  # when app/ is on sys.path
    import data_loader
    from ui_constants import (
        METHOD_LABELS,
        METHOD_ORDER,
        METRIC_LABELS,
        SERIES_COLORS,
        SERIES_STYLES,
        combo_label,
        format_number,
        method_label,
    )


def build_cutoff_history_chart(
    cutoffs_df: pd.DataFrame,
    forecasts_df: pd.DataFrame,
    *,
    program_id: str,
    combo: str,
) -> tuple[go.Figure, bool]:
    actual = data_loader.actual_history(cutoffs_df, program_id, combo)
    forecast = data_loader.forecast_history(forecasts_df, program_id, combo)
    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=actual["year"],
        y=actual["cutoff_30"],
        name="Actual",
        mode="lines+markers",
        visible=True,
        connectgaps=False,
        line={"color": SERIES_COLORS["Actual"], "dash": SERIES_STYLES["Actual"]["dash"]},
        marker={"symbol": SERIES_STYLES["Actual"]["symbol"]},
        customdata=actual[["cutoff", "scale"]].to_numpy(),
        hovertemplate=(
            "Method: %{fullData.name}<br>Year: %{x}<br>Original score: %{customdata[0]:.2f}"
            " (scale %{customdata[1]})<br>30-point score: %{y:.2f}<extra></extra>"
        ),
    ))

    for method in METHOD_ORDER:
        rows = forecast.loc[forecast["method"] == method]
        fig.add_trace(go.Scatter(
            x=rows["year"],
            y=rows["pred_30"],
            name=METHOD_LABELS[method],
            mode="lines+markers",
            visible=True if method in {"B1", "PM"} else "legendonly",
            connectgaps=False,
            line={"color": SERIES_COLORS[method], "dash": SERIES_STYLES[method]["dash"]},
            marker={"symbol": SERIES_STYLES[method]["symbol"]},
            customdata=rows[["pred", "scale", "err_30"]].to_numpy(),
            hovertemplate=(
                "Method: %{fullData.name}<br>Year: %{x}<br>Original score: "
                "%{customdata[0]:.2f} (scale %{customdata[1]})<br>30-point score: %{y:.2f}"
                "<br>Error: %{customdata[2]:.2f}<extra></extra>"
            ),
        ))

    fig.update_layout(
        xaxis={"title": "Year", "range": [2021, 2026], "dtick": 1},
        yaxis_title="Score (30-point scale)",
        hovermode="x unified",
        legend_title_text="Method",
    )
    selected_forecasts = forecasts_df.loc[
        (forecasts_df["program_id"] == program_id) & (forecasts_df["combo"] == combo)
    ]
    needs_note = bool(
        actual["scale"].eq(40).any()
        or actual["formula_change"].eq(1).any()
        or selected_forecasts["scale"].eq(40).any()
        or selected_forecasts["formula_change"].eq(1).any()
    )
    return fig, needs_note


def _scale_text(value: object) -> str:
    """30.0 -> '30' so both PM panels label the scale the same way."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return str(int(number)) if number.is_integer() else f"{number:g}"


def _interpolated_score(curve: pd.DataFrame, share: float) -> float | None:
    points = curve[["score", "p_upper"]].dropna().sort_values("p_upper", kind="stable")
    if len(points) < 2:
        return None
    shares = points["p_upper"].to_numpy(dtype=float)
    scores = points["score"].to_numpy(dtype=float)
    if share < shares[0] or share > shares[-1]:
        return None
    unique_shares, indices = np.unique(shares, return_index=True)
    if len(unique_shares) < 2:
        return None
    return float(np.interp(share, unique_shares, scores[indices]))


def build_pm_mapping_chart(
    pm_row: pd.Series,
    percentile_df: pd.DataFrame,
    *,
    deviation_tol: float = 0.02,
) -> tuple[tuple[go.Figure, go.Figure] | None, str | None, bool]:
    required = {
        "prev_year", "prev_combo", "prev_cutoff", "prev_scale", "prev_dist_id", "p_prev",
        "year", "combo", "pred", "cutoff", "scale", "dist_id", "p_actual",
        "p_actual_clamped",
    }
    missing = sorted(required - set(pm_row.index))
    if missing:
        raise ValueError(f"pm_row is missing column(s): {', '.join(missing)}")

    previous_key = (pm_row["prev_year"], pm_row["prev_dist_id"])
    current_key = (pm_row["year"], pm_row["dist_id"])
    if pd.isna(previous_key[0]) or pd.isna(previous_key[1]):
        return None, f"Missing previous distribution key: year={previous_key[0]}, dist_id={previous_key[1]}.", False
    if pd.isna(current_key[0]) or pd.isna(current_key[1]):
        return None, f"Missing current distribution key: year={current_key[0]}, dist_id={current_key[1]}.", False

    previous = percentile_df.loc[
        (percentile_df["year"] == int(previous_key[0]))
        & (percentile_df["dist_id"] == previous_key[1])
    ].sort_values("score")
    current = percentile_df.loc[
        (percentile_df["year"] == int(current_key[0]))
        & (percentile_df["dist_id"] == current_key[1])
    ].sort_values("score")
    if previous.empty:
        return None, (
            f"Missing percentile data for year={int(previous_key[0])}, "
            f"dist_id={previous_key[1]}."
        ), False
    if current.empty:
        return None, (
            f"Missing percentile data for year={int(current_key[0])}, "
            f"dist_id={current_key[1]}."
        ), False
    if pd.isna(pm_row["p_prev"]) or pd.isna(pm_row["pred"]):
        return None, "Missing p_prev or PM forecast for the selected row.", False

    p_prev = float(pm_row["p_prev"])
    previous_figure = go.Figure()
    current_figure = go.Figure()
    curve_style = {"color": SERIES_COLORS["B1"], "width": 2}
    for figure, curve, name in (
        (previous_figure, previous, "Previous percentile curve"),
        (current_figure, current, "Current percentile curve"),
    ):
        figure.add_trace(go.Scatter(
            x=curve["score"],
            y=curve["p_upper"],
            name=name,
            mode="lines",
            line=curve_style,
            hovertemplate=(
                "Score: %{x:.2f}<br>Top %{y:.2%}<extra>%{fullData.name}</extra>"
            ),
        ))

    previous_figure.add_trace(go.Scatter(
        x=[pm_row["prev_cutoff"]],
        y=[p_prev],
        name="Previous cutoff",
        mode="markers",
        marker={"color": SERIES_COLORS["Actual"], "symbol": "diamond", "size": 10},
        hovertemplate=(
            "Score: %{x:.2f}<br>Top %{y:.2%}<extra>%{fullData.name}</extra>"
        ),
    ))
    current_figure.add_trace(go.Scatter(
        x=[pm_row["pred"]],
        y=[p_prev],
        name="PM forecast",
        mode="markers",
        marker={"color": SERIES_COLORS["PM"], "symbol": "triangle-up", "size": 11},
        hovertemplate=(
            "Score: %{x:.2f}<br>Top %{y:.2%}<extra>%{fullData.name}</extra>"
        ),
    ))
    if not bool(pm_row["p_actual_clamped"]) and pd.notna(pm_row["p_actual"]):
        current_figure.add_trace(go.Scatter(
            x=[pm_row["cutoff"]],
            y=[pm_row["p_actual"]],
            name="Actual cutoff",
            mode="markers",
            marker={"color": SERIES_COLORS["Actual"], "symbol": "circle", "size": 10},
            hovertemplate=(
                "Score: %{x:.2f}<br>Top %{y:.2%}<extra>%{fullData.name}</extra>"
            ),
        ))

    for figure in (previous_figure, current_figure):
        figure.add_hline(
            y=p_prev,
            line_dash="dash",
            line_color=SERIES_COLORS["PM"],
            opacity=0.7,
        )
        figure.update_layout(
            font={"family": "Inter, sans-serif", "size": 12},
            hovermode="closest",
            legend_title_text="Percentile mapping",
            margin={"l": 48, "r": 16, "t": 48, "b": 48},
        )
        figure.update_yaxes(title_text="Top p%", tickformat=".0%", range=[0, 1])
    previous_figure.update_layout(title_text=f"Previous year ({int(previous_key[0])})")
    current_figure.update_layout(title_text=f"Current year ({int(current_key[0])})")
    previous_figure.update_xaxes(title_text=f"Score ({_scale_text(pm_row['prev_scale'])}-point scale)")
    current_figure.update_xaxes(title_text=f"Score ({_scale_text(pm_row['scale'])}-point scale)")

    expected_score = _interpolated_score(current, p_prev)
    off_curve = (
        expected_score is not None
        and abs(float(pm_row["pred"]) - expected_score) > deviation_tol
    )
    return (previous_figure, current_figure), None, off_curve


def build_forest_plot(
    main_ci_df: pd.DataFrame,
    sens_ci_df: pd.DataFrame | None = None,
) -> go.Figure:
    """Plot stored MAE differences and bootstrap intervals for main/sensitivity views."""
    datasets = [("Program cluster", main_ci_df)]
    if sens_ci_df is not None:
        datasets.append(("University cluster", sens_ci_df))

    required = {"method", "value", "ci_lo", "ci_hi", "significant"}
    for label, frame in datasets:
        missing = sorted(required - set(frame.columns))
        if missing and not frame.empty:
            raise ValueError(f"{label} CI data is missing column(s): {', '.join(missing)}")

    fig = make_subplots(
        rows=1,
        cols=len(datasets),
        subplot_titles=[label for label, _ in datasets],
        horizontal_spacing=0.16 if len(datasets) > 1 else 0.1,
    )
    marker_styles = (
        (True, "significant", "diamond", SERIES_COLORS["PM"]),
        (False, "not significant", "circle", SERIES_COLORS["B1"]),
    )
    for col, (label, frame) in enumerate(datasets, start=1):
        for is_significant, status, symbol, color in marker_styles:
            selected = frame.loc[frame["significant"].fillna(0).eq(int(is_significant))]
            values = pd.to_numeric(selected["value"], errors="coerce")
            lower = pd.to_numeric(selected["ci_lo"], errors="coerce")
            upper = pd.to_numeric(selected["ci_hi"], errors="coerce")
            if values.isna().any() or lower.isna().any() or upper.isna().any():
                raise ValueError(f"{label} CI data contains a missing estimate or bound")
            if (lower > values).any() or (values > upper).any():
                raise ValueError(f"{label} CI bounds must contain their estimate")

            fig.add_trace(
                go.Scatter(
                    x=values,
                    y=selected["method"].map(method_label),
                    name=f"{label}: {status}",
                    mode="markers",
                    marker={"symbol": symbol, "color": color, "size": 10},
                    error_x={
                        "type": "data",
                        "symmetric": False,
                        "array": (upper - values).tolist(),
                        "arrayminus": (values - lower).tolist(),
                        "thickness": 1.5,
                        "width": 4,
                    },
                    customdata=pd.DataFrame(
                        {"ci_lo": lower, "ci_hi": upper}
                    ).to_numpy(),
                    hovertemplate=(
                        f"%{{y}}<br>{METRIC_LABELS['diff_MAE']}: %{{x:.3f}}"
                        "<br>95% CI: [%{customdata[0]:.3f}, %{customdata[1]:.3f}]"
                        "<extra>%{fullData.name}</extra>"
                    ),
                ),
                row=1,
                col=col,
            )
        fig.add_vline(
            x=0,
            line_dash="dash",
            line_color="#64748B",
            line_width=1,
            row=1,
            col=col,
        )
        fig.update_xaxes(title_text=METRIC_LABELS["diff_MAE"], row=1, col=col)
        fig.update_yaxes(autorange="reversed", row=1, col=col)

    fig.update_layout(
        title="Differences in MAE with bootstrap confidence intervals",
        hovermode="closest",
        legend_title_text="Bootstrap significance",
    )
    return fig


def build_rq2_mae_chart(
    lines_df: pd.DataFrame,
    diff_df: pd.DataFrame,
) -> go.Figure:
    """Plot stored annual MAE points above PM-B1 bootstrap differences."""
    line_required = {"year", "method", "MAE"}
    missing = sorted(line_required - set(lines_df.columns))
    if missing:
        raise ValueError(f"RQ2 MAE lines are missing column(s): {', '.join(missing)}")
    diff_required = {"year", "method", "MAE", "ci_lo", "ci_hi"}
    missing = sorted(diff_required - set(diff_df.columns))
    if missing and not diff_df.empty:
        raise ValueError(f"RQ2 MAE differences are missing column(s): {', '.join(missing)}")

    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.16,
        row_heights=[0.65, 0.35],
        subplot_titles=(
            f"{METRIC_LABELS['MAE']} by admission year",
            f"PM − B1 {METRIC_LABELS['MAE']} difference",
        ),
    )
    for method in METHOD_ORDER:
        rows = lines_df.loc[lines_df["method"] == method].sort_values("year", kind="stable")
        if rows.empty:
            continue
        fig.add_trace(
            go.Scatter(
                x=rows["year"],
                y=rows["MAE"],
                name=METHOD_LABELS[method],
                mode="lines+markers",
                connectgaps=False,
                line={
                    "color": SERIES_COLORS[method],
                    "dash": SERIES_STYLES[method]["dash"],
                },
                marker={"symbol": SERIES_STYLES[method]["symbol"]},
                hovertemplate=(
                    f"Method: %{{fullData.name}}<br>Year: %{{x}}<br>"
                    f"{METRIC_LABELS['MAE']}: %{{y:.3f}}<extra></extra>"
                ),
            ),
            row=1,
            col=1,
        )

    differences = diff_df.loc[diff_df["method"].eq("PM-B1")].sort_values(
        "year", kind="stable"
    )
    if not differences.empty:
        estimate = pd.to_numeric(differences["MAE"], errors="coerce")
        lower = pd.to_numeric(differences["ci_lo"], errors="coerce")
        upper = pd.to_numeric(differences["ci_hi"], errors="coerce")
        if estimate.isna().any() or lower.isna().any() or upper.isna().any():
            raise ValueError("PM-B1 MAE differences contain a missing estimate or bound")
        if (lower > estimate).any() or (estimate > upper).any():
            raise ValueError("PM-B1 CI bounds must contain their estimate")
        fig.add_trace(
            go.Scatter(
                x=differences["year"],
                y=estimate,
                name=method_label("PM-B1"),
                mode="lines+markers",
                line={"color": SERIES_COLORS["PM"], "dash": SERIES_STYLES["PM"]["dash"]},
                marker={"symbol": SERIES_STYLES["PM"]["symbol"]},
                error_y={
                    "type": "data",
                    "symmetric": False,
                    "array": (upper - estimate).tolist(),
                    "arrayminus": (estimate - lower).tolist(),
                    "thickness": 1.5,
                    "width": 4,
                },
                hovertemplate=(
                    "Year: %{x}<br>PM − B1: %{customdata[2]}"
                    "<br>95% CI: [%{customdata[0]}, %{customdata[1]}]"
                    "<extra></extra>"
                ),
                customdata=pd.DataFrame({
                    "ci_lo": [format_number(value, digits=3) for value in lower],
                    "ci_hi": [format_number(value, digits=3) for value in upper],
                    "estimate": [format_number(value, digits=3) for value in estimate],
                }).to_numpy(),
            ),
            row=2,
            col=1,
        )
    fig.add_hline(y=0, line_dash="dash", line_color="#64748B", row=2, col=1)
    fig.update_yaxes(title_text=METRIC_LABELS["MAE"], row=1, col=1)
    fig.update_yaxes(title_text=METRIC_LABELS["diff_MAE"], row=2, col=1)
    fig.update_xaxes(
        title_text="Admission year",
        tickmode="array",
        tickvals=[2023, 2024, 2025, 2026],
    )
    fig.update_layout(
        height=600,
        hovermode="x unified",
        legend_title_text="Method",
        margin={"l": 48, "r": 24, "t": 72, "b": 48},
    )
    return fig


def build_rq2_combo_scatter(
    combo_df: pd.DataFrame,
    slopes_df: pd.DataFrame,
    rows_df: pd.DataFrame | None = None,
    *,
    show_rows: bool = False,
) -> go.Figure:
    """Plot exported combo MAEs and stored slopes in one panel per year."""
    combo_required = {"year", "combo_group", "method", "n", "abs_dlogN", "MAE"}
    missing = sorted(combo_required - set(combo_df.columns))
    if missing:
        raise ValueError(f"RQ2 combo data is missing column(s): {', '.join(missing)}")
    slope_required = {
        "sample", "method", "year", "x_range", "slope", "intercept", "interpretable",
    }
    missing = sorted(slope_required - set(slopes_df.columns))
    if missing:
        raise ValueError(f"RQ2 slope data is missing column(s): {', '.join(missing)}")
    if show_rows and rows_df is None:
        raise ValueError("rows_df is required when show_rows=True")
    if rows_df is not None:
        row_required = {"year", "method", "abs_dlogN", "abs_err"}
        missing = sorted(row_required - set(rows_df.columns))
        if missing:
            raise ValueError(f"RQ2 row data is missing column(s): {', '.join(missing)}")

    points = combo_df.copy()
    points["year"] = pd.to_numeric(points["year"], errors="coerce")
    points["n"] = pd.to_numeric(points["n"], errors="coerce")
    points["abs_dlogN"] = pd.to_numeric(points["abs_dlogN"], errors="coerce")
    points["MAE"] = pd.to_numeric(points["MAE"], errors="coerce")
    if points[["year", "n", "abs_dlogN", "MAE"]].isna().any().any():
        raise ValueError("RQ2 combo data contains a missing or invalid plotting value")
    if points["n"].lt(0).any():
        raise ValueError("RQ2 combo counts must not be negative")

    years = (2023, 2024, 2025, 2026)
    fig = make_subplots(
        rows=1,
        cols=len(years),
        subplot_titles=[str(year) for year in years],
        horizontal_spacing=0.08,
    )
    for col, year in enumerate(years, start=1):
        year_points = points.loc[points["year"] == year]
        for method in METHOD_ORDER:
            selected = year_points.loc[year_points["method"] == method].sort_values(
                "combo_group", kind="stable"
            )
            if selected.empty:
                continue
            sizes = [2.5 * float(value) ** 0.5 for value in selected["n"]]
            fig.add_trace(
                go.Scatter(
                    x=selected["abs_dlogN"],
                    y=selected["MAE"],
                    name=METHOD_LABELS[method],
                    mode="markers",
                    marker={
                        "color": SERIES_COLORS[method],
                        "symbol": SERIES_STYLES[method]["symbol"],
                        "size": sizes,
                        "opacity": 0.85,
                    },
                    customdata=pd.DataFrame({
                        "combo": selected["combo_group"].map(combo_label),
                        "n": selected["n"],
                    }).to_numpy(),
                    hovertemplate=(
                        "Combination: %{customdata[0]}<br>Method: %{fullData.name}"
                        f"<br>|Δlog N|: %{{x:.3f}}<br>{METRIC_LABELS['MAE']}: %{{y:.3f}}"
                        "<br>Programs: %{customdata[1]}<extra></extra>"
                    ),
                    showlegend=(year == years[0]),
                ),
                row=1,
                col=col,
            )

        # Slopes are only drawn for 2025: in the other years x_range < 0.05 (Methodology 7.2).
        slopes = slopes_df.loc[pd.to_numeric(slopes_df["year"], errors="coerce") == year]
        if year != 2025:
            slopes = slopes.iloc[0:0]
        for slope_row in slopes.itertuples(index=False):
            line_points = year_points
            sample = str(slope_row.sample)
            if sample == "2025_drop_B00":
                line_points = line_points.loc[line_points["combo_group"] != "B00"]
            if line_points.empty:
                continue
            x_values = pd.to_numeric(line_points["abs_dlogN"], errors="coerce")
            x_min, x_max = float(x_values.min()), float(x_values.max())
            xs = [x_min, x_max]
            ys = [
                float(slope_row.intercept) + float(slope_row.slope) * x
                for x in xs
            ]
            interpretable = bool(slope_row.interpretable)
            status = "interpretable" if interpretable else "descriptive"
            fig.add_trace(
                go.Scatter(
                    x=xs,
                    y=ys,
                    name=(
                        f"{year} {method_label(str(slope_row.method))} "
                        f"regression ({sample}, {status})"
                    ),
                    mode="lines",
                    line={
                        "color": SERIES_COLORS[slope_row.method],
                        "dash": "solid" if interpretable else "dot",
                        "width": 2,
                    },
                    hovertemplate=(
                        f"Year: {year}<br>Method: {method_label(str(slope_row.method))}"
                        f"<br>Sample: {sample}<br>x range: {float(slope_row.x_range):.3f}"
                        f"<br>Slope line (descriptive)<br>|Δlog N|: %{{x:.3f}}"
                        f"<br>{METRIC_LABELS['MAE']}: %{{y:.3f}}"
                        "<extra></extra>"
                    ),
                    showlegend=True,
                ),
                row=1,
                col=col,
            )

        if show_rows and rows_df is not None:
            raw = rows_df.loc[pd.to_numeric(rows_df["year"], errors="coerce") == year]
            for method in METHOD_ORDER:
                selected_rows = raw.loc[raw["method"] == method]
                if selected_rows.empty:
                    continue
                fig.add_trace(
                    go.Scatter(
                        x=selected_rows["abs_dlogN"],
                        y=selected_rows["abs_err"],
                        name=f"Row-level {METHOD_LABELS[method]}",
                        mode="markers",
                        marker={
                            "color": SERIES_COLORS[method],
                            "size": 5,
                            "opacity": 0.25,
                        },
                        hovertemplate=(
                            f"Year: {year}<br>Method: {METHOD_LABELS[method]}<br>"
                            "|Δlog N|: %{x:.3f}<br>Absolute error: %{y:.3f}<extra></extra>"
                        ),
                        showlegend=(year == years[0]),
                    ),
                    row=1,
                    col=col,
                )

        fig.update_xaxes(title_text="|Δlog N|", row=1, col=col)
        fig.update_yaxes(title_text=METRIC_LABELS["MAE"], row=1, col=col)

    fig.update_layout(
        height=380,
        hovermode="closest",
        legend={"orientation": "h", "y": -0.28},
        font={"size": 10},
        margin={"l": 30, "r": 8, "t": 54, "b": 78},
    )
    fig.update_annotations(font={"size": 11})
    fig.update_xaxes(title_font={"size": 9}, tickfont={"size": 9})
    fig.update_yaxes(title_font={"size": 9}, tickfont={"size": 9})
    return fig


def build_rq2_combo_stats_chart(stats_df: pd.DataFrame) -> go.Figure:
    """Show every exported combo distribution without aggregating across formula IDs."""
    required = {"year", "dist_id", "combo", "scale", "N", "mean_30"}
    missing = sorted(required - set(stats_df.columns))
    if missing:
        raise ValueError(f"RQ2 combo stats are missing column(s): {', '.join(missing)}")

    stats = stats_df.copy()
    stats["year"] = pd.to_numeric(stats["year"], errors="coerce")
    stats["N"] = pd.to_numeric(stats["N"], errors="coerce")
    stats["mean_30"] = pd.to_numeric(stats["mean_30"], errors="coerce")
    if stats[["year", "N", "mean_30"]].isna().any().any():
        raise ValueError("RQ2 combo stats contain a missing or invalid plotting value")

    colors = ("#6B7280", "#2E8B7E", "#2563EB", "#E8935E", "#7C3AED")
    combos = sorted(stats["combo"].dropna().unique())
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.16,
        subplot_titles=("Candidate count (N)", "Mean score (30-point scale)"),
    )
    for index, combo in enumerate(combos):
        selected = stats.loc[stats["combo"] == combo].sort_values(
            ["year", "dist_id"], kind="stable"
        )
        customdata = selected[["dist_id", "scale"]].to_numpy()
        color = colors[index % len(colors)]
        fig.add_trace(
            go.Scatter(
                x=selected["year"],
                y=selected["N"],
                name=f"{combo_label(combo)} · candidate count",
                mode="markers",
                marker={"color": color, "size": 7},
                customdata=customdata,
                hovertemplate=(
                    "Year: %{x}<br>Combination: "
                    f"{combo_label(combo)}<br>Distribution: %{{customdata[0]}}"
                    "<br>Scale: %{customdata[1]}<br>Candidates: %{y:,}<extra></extra>"
                ),
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=selected["year"],
                y=selected["mean_30"],
                name=f"{combo_label(combo)} · mean score",
                mode="markers",
                marker={"color": color, "size": 7},
                customdata=customdata,
                showlegend=False,
                hovertemplate=(
                    "Year: %{x}<br>Combination: "
                    f"{combo_label(combo)}<br>Distribution: %{{customdata[0]}}"
                    "<br>Scale: %{customdata[1]}<br>Mean score: %{y:.2f}<extra></extra>"
                ),
            ),
            row=2,
            col=1,
        )
    fig.update_yaxes(title_text="Candidates", row=1, col=1)
    fig.update_yaxes(title_text="Mean score (30-point scale)", row=2, col=1)
    fig.update_xaxes(
        title_text="Year",
        tickmode="array",
        tickvals=[2021, 2022, 2023, 2024, 2025, 2026],
        row=2,
        col=1,
    )
    fig.update_layout(
        height=600,
        hovermode="closest",
        legend_title_text="Combination",
        margin={"l": 48, "r": 24, "t": 72, "b": 48},
    )
    return fig
