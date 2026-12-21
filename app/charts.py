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
        CHART_FONT,
        UI_TOKENS,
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
        CHART_FONT,
        UI_TOKENS,
        combo_label,
        format_number,
        method_label,
    )


def _style(fig: go.Figure) -> go.Figure:
    """Shared chart look: app font, ink text, light grid, transparent background."""
    fig.update_layout(
        font={"family": CHART_FONT, "size": 13, "color": UI_TOKENS["text"]},
        hoverlabel={"font": {"family": CHART_FONT}},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_xaxes(gridcolor="#E6EBF2", zerolinecolor="#C9D3E0")
    fig.update_yaxes(gridcolor="#E6EBF2", zerolinecolor="#C9D3E0")
    return fig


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
    return _style(fig), needs_note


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

    # Zoom on the part of the curve that matters: cutoffs sit in the top few percent,
    # so a 0–100% axis would squeeze every marker into one corner.
    p_actual = pm_row["p_actual"]
    shares = [p_prev] + ([float(p_actual)] if pd.notna(p_actual) else [])
    y_top = min(1.0, max(max(shares) * 2.5, 0.05))
    for figure, curve, scores in (
        (previous_figure, previous, [float(pm_row["prev_cutoff"])]),
        (current_figure, current, [float(pm_row["pred"]), float(pm_row["cutoff"])]),
    ):
        x_low = _interpolated_score(curve, y_top)
        x_values = pd.to_numeric(curve["score"], errors="coerce")
        x_low = min([x_low if x_low is not None else float(x_values.min())] + scores)
        x_high = max([float(x_values.max())] + scores)
        pad = max((x_high - x_low) * 0.06, 0.2)
        figure.add_hline(
            y=p_prev,
            line_dash="dash",
            line_color=SERIES_COLORS["PM"],
            opacity=0.8,
            annotation_text=f"top {p_prev:.2%}",
            annotation_position="top left",
            annotation_font={"color": SERIES_COLORS["PM"], "size": 12},
        )
        _style(figure)
        figure.update_layout(
            hovermode="closest",
            showlegend=True,
            legend={"orientation": "h", "y": -0.3, "x": 0, "title_text": ""},
            margin={"l": 56, "r": 16, "t": 48, "b": 24},
        )
        figure.update_xaxes(range=[x_low - pad, x_high + pad])
        figure.update_yaxes(title_text="Share of candidates at or above", tickformat=".0%",
                            range=[0, y_top])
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
        subplot_titles=[
            {"Program cluster": "Resampling programs (main)",
             "University cluster": "Resampling universities (check)"}.get(label, label)
            for label, _ in datasets
        ],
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

    n_rows = max(
        [frame["method"].nunique() for _, frame in datasets if "method" in frame] + [1]
    )
    fig.update_layout(
        title="Differences in MAE with bootstrap confidence intervals",
        hovermode="closest",
        legend_title_text="Bootstrap significance",
        legend={"orientation": "h", "y": -0.35, "x": 0},
        height=200 + 46 * n_rows,
        margin={"t": 70, "b": 40},
    )
    return _style(fig)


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
    return _style(fig)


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
    return _style(fig)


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
    return _style(fig)


def build_rq2_2025_chart(combo_df: pd.DataFrame, slopes_df: pd.DataFrame) -> go.Figure:
    """2025 only: MAE per combination against |ΔlogN|, each point labelled with its combination."""
    required = {"year", "combo_group", "method", "n", "abs_dlogN", "MAE"}
    missing = sorted(required - set(combo_df.columns))
    if missing:
        raise ValueError(f"RQ2 combo data is missing column(s): {', '.join(missing)}")
    year = pd.to_numeric(combo_df["year"], errors="coerce")
    data = combo_df.loc[year == 2025]
    if data.empty:
        raise ValueError("RQ2 combo data has no 2025 rows")
    fig = go.Figure()
    for method in ("B1", "PM"):
        points = data.loc[data["method"] == method].sort_values("abs_dlogN")
        if points.empty:
            continue
        style = SERIES_STYLES[method]
        fig.add_trace(go.Scatter(
            x=points["abs_dlogN"],
            y=points["MAE"],
            mode="markers+text",
            name=METHOD_LABELS[method],
            text=[f"{combo} (n={int(n)})" for combo, n in zip(points["combo_group"], points["n"])],
            textposition="top center" if method == "PM" else "bottom center",
            textfont={"color": SERIES_COLORS[method], "size": 12},
            marker={"color": SERIES_COLORS[method], "symbol": style["symbol"],
                    "size": 8 + 2.2 * np.sqrt(points["n"].astype(float))},
            hovertemplate=("%{text}<br>|Δlog N|: %{x:.2f}<br>MAE: %{y:.3f}"
                           f"<extra>{METHOD_LABELS[method]}</extra>"),
        ))
        slope = slopes_df.loc[
            (pd.to_numeric(slopes_df["year"], errors="coerce") == 2025)
            & (slopes_df["method"] == method)
            & (slopes_df["sample"].astype(str) == "all")
        ]
        if not slope.empty:
            row = slope.iloc[0]
            xs = [float(points["abs_dlogN"].min()), float(points["abs_dlogN"].max())]
            fig.add_trace(go.Scatter(
                x=xs,
                y=[float(row["intercept"]) + float(row["slope"]) * x for x in xs],
                mode="lines",
                name=f"{method} trend (slope {float(row['slope']):+.2f})",
                line={"color": SERIES_COLORS[method], "dash": style["dash"], "width": 1.5},
                hoverinfo="skip",
            ))
    fig.update_layout(
        title="2025: forecast error by combination",
        xaxis_title="Change in candidate count, |Δlog N| (2024 → 2025)",
        yaxis_title="Mean absolute error (MAE)",
        legend={"orientation": "h", "y": -0.25, "x": 0},
        height=440,
        margin={"t": 60},
    )
    return _style(fig)


# ---------------------------------------------------------------------------
# Charts added for the research-presentation layout (Simple view, grid, RQ visuals)
# ---------------------------------------------------------------------------
_FEATURE_LABELS = {
    "C_prev_30": "Last year's cutoff",
    "p_prev": "Last year's percentile",
    "pm_pred_30": "PM forecast",
    "dTop10": "Change in top-10% score",
    "dMedian": "Change in median score",
    "field_cntt": "Field: IT",
    "field_kinh_doanh": "Field: Business",
    "field_ky_thuat": "Field: Engineering",
    "field_ngon_ngu": "Field: Languages",
    "field_su_pham": "Field: Teacher education",
    "field_suc_khoe": "Field: Health",
}


def build_mae_bars(points: pd.DataFrame, methods: tuple[str, ...]) -> go.Figure:
    """Simple view: one horizontal bar per method, PM in its own colour, lowest at the top."""
    mae = points.loc[points["metric"].eq("MAE") & points["method"].isin(methods)].copy()
    if mae.empty:
        raise ValueError("No MAE rows to plot")
    mae["value"] = pd.to_numeric(mae["value"], errors="coerce")
    mae = mae.sort_values("value", ascending=False)
    fig = go.Figure(go.Bar(
        x=mae["value"],
        y=mae["method"].map(method_label),
        orientation="h",
        marker_color=[SERIES_COLORS["PM"] if m == "PM" else "#B8C2D1" for m in mae["method"]],
        text=[f"{v:.2f}" for v in mae["value"]],
        textposition="outside",
        hovertemplate="%{y}: %{x:.3f} points<extra></extra>",
    ))
    fig.update_layout(
        height=90 + 44 * len(mae),
        margin={"l": 8, "r": 40, "t": 10, "b": 40},
        xaxis_title="Average miss, points on a 30-point scale (lower is better)",
        showlegend=False,
    )
    fig.update_xaxes(range=[0, float(mae["value"].max()) * 1.18])
    return _style(fig)


def build_stability_chart(stability: pd.DataFrame) -> go.Figure:
    """RQ1: MAE by tercile of |percentile shift|, B1 / B2 / PM side by side."""
    rows = stability.loc[stability["grouping"].eq("tercile")].copy()
    if rows.empty:
        raise ValueError("rq1_stability.csv has no tercile rows")
    names = {"stable": "Rank kept<br>(most stable third)", "middle": "Middle third",
             "unstable": "Rank moved<br>(least stable third)"}
    rows["x"] = [
        f"{names.get(str(g), g)}<br><span style='font-size:11px'>|shift| {lo:.2f}–{hi:.2f} pp</span>"
        for g, lo, hi in zip(rows["group"], rows["abs_shift_from"], rows["abs_shift_to"])
    ]
    fig = go.Figure()
    for method in ("B1", "B2", "PM"):
        fig.add_trace(go.Bar(
            x=rows["x"], y=rows[method], name=METHOD_LABELS[method],
            marker_color=SERIES_COLORS[method] if method == "PM" else (
                "#9AA5B5" if method == "B1" else "#C9D1DC"),
            text=[f"{v:.2f}" for v in rows[method]], textposition="outside",
            hovertemplate="%{x}<br>%{y:.3f} points<extra>" + METHOD_LABELS[method] + "</extra>",
        ))
    fig.update_layout(
        barmode="group",
        height=380,
        yaxis_title="Mean absolute error (MAE)",
        legend={"orientation": "h", "y": -0.28, "x": 0},
        margin={"t": 20},
    )
    return _style(fig)


def build_distribution_overlay(
    percentiles: pd.DataFrame, combo_stats: pd.DataFrame, combo: str,
    years: tuple[int, int] = (2024, 2025),
) -> go.Figure:
    """RQ2: share of candidates at each score (30-point scale, 1-point bins), two years."""
    fig = go.Figure()
    colors = {years[0]: "#9AA5B5", years[1]: "#B45309"}
    for year in years:
        stat = combo_stats.loc[
            (pd.to_numeric(combo_stats["year"], errors="coerce") == year)
            & (combo_stats["combo"] == combo)
        ]
        if stat.empty:
            continue
        stat = stat.iloc[0]
        table = percentiles.loc[
            (pd.to_numeric(percentiles["year"], errors="coerce") == year)
            & (percentiles["dist_id"] == stat["dist_id"])
        ]
        if table.empty:
            continue
        score_30 = pd.to_numeric(table["score"], errors="coerce") * 30.0 / float(stat["scale"])
        bins = score_30.round()  # 1-point bins: finer bins zig-zag on quarter-point scores
        share = table["n_eq"].groupby(bins).sum() / float(table["N"].iloc[0])
        fig.add_trace(go.Scatter(
            x=share.index, y=share.values, mode="lines", line_shape="hvh",
            name=f"{year}: {int(table['N'].iloc[0]):,} candidates",
            line={"color": colors[year], "width": 2.5 if year == years[1] else 2},
            fill="tozeroy" if year == years[0] else None,
            fillcolor="rgba(154,165,181,0.18)",
            hovertemplate=f"{year}<br>Score %{{x:.1f}}: %{{y:.2%}} of candidates<extra></extra>",
        ))
    if not fig.data:
        raise ValueError(f"No distribution rows for {combo}")
    fig.update_layout(
        height=360,
        xaxis_title="Total score (30-point scale)",
        yaxis_title="Share of candidates",
        yaxis_tickformat=".1%",
        legend={"orientation": "h", "y": -0.25, "x": 0},
        margin={"t": 20},
    )
    return _style(fig)


def build_coef_chart(coefficients: pd.DataFrame) -> go.Figure:
    """RQ3: average absolute standardised coefficient of the score features, Ridge vs Hybrid.
    The six field indicators are left to the caption: each is small."""
    data = coefficients.loc[[i for i in coefficients.index if not str(i).startswith("field_")]].copy()
    data.index = [_FEATURE_LABELS.get(str(i), str(i)) for i in data.index]
    data = data.sort_values("Hybrid", ascending=True, na_position="first")
    fig = go.Figure()
    for method, color in (("Ridge", _GREY), ("Hybrid", UI_TOKENS["text"])):
        fig.add_trace(go.Bar(
            y=data.index, x=data[method], orientation="h", name=METHOD_LABELS[method],
            marker_color=color,
            text=[f"{v:.2f}" if pd.notna(v) else "" for v in data[method]],
            textposition="outside",
            hovertemplate="%{y}: %{x:.3f}<extra>" + METHOD_LABELS[method] + "</extra>",
        ))
    fig.update_layout(
        barmode="group",
        height=120 + 52 * len(data),
        xaxis_title="Average |standardised coefficient|",
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0},
        margin={"l": 8, "t": 40, "r": 30},
    )
    return _style(fig)


# ---------------------------------------------------------------------------
# Simplified single-message charts (one chart, one idea)
# ---------------------------------------------------------------------------
_GREY = "#9AA5B5"
_LIGHT = "#C9D1DC"


def build_pm_story_chart(pm_row: pd.Series, percentile_df: pd.DataFrame) -> go.Figure:
    """One chart for the whole PM step: last year's and this year's curves on one 30-point
    axis, the kept share as a dashed line, and an arrow from last year's cutoff to the forecast."""
    prev_year, year = int(pm_row["prev_year"]), int(pm_row["year"])
    prev = percentile_df.loc[(percentile_df["year"] == prev_year)
                             & (percentile_df["dist_id"] == pm_row["prev_dist_id"])]
    cur = percentile_df.loc[(percentile_df["year"] == year)
                            & (percentile_df["dist_id"] == pm_row["dist_id"])]
    if prev.empty or cur.empty or pd.isna(pm_row["p_prev"]):
        raise ValueError("Percentile data for this example is missing")
    p_prev = float(pm_row["p_prev"])
    to30_prev = 30.0 / float(pm_row["prev_scale"])
    to30 = 30.0 / float(pm_row["scale"])
    prev_cut = float(pm_row["prev_cutoff"]) * to30_prev
    pred = float(pm_row["pred"]) * to30
    actual = float(pm_row["cutoff"]) * to30
    p_actual = pm_row["p_actual"]

    y_top = min(1.0, max(p_prev * 2.6, (float(p_actual) if pd.notna(p_actual) else 0) * 1.4, 0.05))
    lows = [s for s in (_interpolated_score(prev, y_top), _interpolated_score(cur, y_top)) if s]
    x_low = min([lows[0] * to30_prev if lows else prev_cut] + ([lows[-1] * to30] if lows else [])
                + [prev_cut, pred, actual]) - 0.4
    x_high = min(30.0, max(prev_cut, pred, actual) + 1.6)

    fig = go.Figure()
    for curve, scale, name, color, dash in (
        (prev, to30_prev, f"{prev_year} candidates", _GREY, "dot"),
        (cur, to30, f"{year} candidates", UI_TOKENS["text"], "solid"),
    ):
        fig.add_trace(go.Scatter(
            x=curve["score"] * scale, y=curve["p_upper"], name=name, mode="lines",
            line={"color": color, "width": 2.5, "dash": dash},
            hovertemplate="Score %{x:.2f}: top %{y:.2%}<extra>" + name + "</extra>",
        ))
    fig.add_hline(y=p_prev, line_dash="dash", line_color=SERIES_COLORS["PM"], line_width=1.5)
    fig.add_trace(go.Scatter(
        x=[prev_cut], y=[p_prev], mode="markers", name=f"{prev_year} cutoff",
        marker={"color": _GREY, "size": 12, "symbol": "diamond",
                "line": {"color": "#FFFFFF", "width": 1.5}},
        hovertemplate=f"{prev_year} cutoff {prev_cut:.2f}: top {p_prev:.2%}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=[pred], y=[p_prev], mode="markers", name="PM forecast",
        marker={"color": SERIES_COLORS["PM"], "size": 14, "symbol": "circle",
                "line": {"color": "#FFFFFF", "width": 1.5}},
        hovertemplate=f"PM forecast {pred:.2f}<extra></extra>",
    ))
    if pd.notna(p_actual) and not bool(pm_row.get("p_actual_clamped", False)):
        fig.add_trace(go.Scatter(
            x=[actual], y=[float(p_actual)], mode="markers", name=f"Actual {year} cutoff",
            marker={"color": UI_TOKENS["text"], "size": 12, "symbol": "x"},
            hovertemplate=f"Actual cutoff {actual:.2f}<extra></extra>",
        ))
    fig.add_annotation(x=pred, y=p_prev, ax=prev_cut, ay=p_prev, xref="x", yref="y",
                       axref="x", ayref="y", showarrow=True, arrowhead=3, arrowsize=1.2,
                       arrowwidth=1.8, arrowcolor=SERIES_COLORS["PM"], text="")
    fig.add_annotation(x=x_low, y=p_prev, xanchor="left", yanchor="bottom", showarrow=False,
                       text=f"keep the top {p_prev:.2%}",
                       font={"color": SERIES_COLORS["PM"], "size": 12})
    fig.update_layout(
        height=380, margin={"l": 10, "r": 10, "t": 50, "b": 10},
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0},
        xaxis_title="Total score (30-point scale)",
        yaxis_title="Candidates at or above",
        hovermode="closest",
    )
    fig.update_xaxes(range=[x_low, x_high])
    fig.update_yaxes(range=[0, y_top], tickformat=".0%")
    return _style(fig)


def build_methods_dot_chart(row_df: pd.DataFrame) -> go.Figure:
    """Each method's forecast as one dot on the 30-point scale, with the actual cutoff as a line."""
    rows = row_df.loc[row_df["method"].isin(METHOD_ORDER) & row_df["pred_30"].notna()].copy()
    if rows.empty:
        raise ValueError("No forecasts for this row")
    actual = float(rows["actual_30"].dropna().iloc[0])
    order = [m for m in METHOD_ORDER if m in set(rows["method"])]
    rows = rows.set_index("method").loc[order].reset_index()
    labels = [METHOD_LABELS[m] for m in rows["method"]]
    fig = go.Figure()
    for label, value in zip(labels, rows["pred_30"]):
        fig.add_shape(type="line", x0=actual, x1=float(value), y0=label, y1=label,
                      line={"color": _LIGHT, "width": 3})
    fig.add_trace(go.Scatter(
        x=rows["pred_30"], y=labels, mode="markers+text",
        marker={"size": 13, "color": [SERIES_COLORS["PM"] if m == "PM" else _GREY
                                      for m in rows["method"]]},
        text=[f"{e:+.2f}".replace("-", "−") for e in rows["err_30"]],
        textposition=["middle left" if e < 0 else "middle right" for e in rows["err_30"]],
        textfont={"size": 12},
        hovertemplate="%{y}: %{x:.2f}<extra></extra>",
        showlegend=False,
    ))
    fig.add_vline(x=actual, line_color=UI_TOKENS["text"], line_width=2)
    fig.add_annotation(x=actual, y=1.0, yref="paper", yanchor="bottom", xanchor="left",
                       xshift=6, showarrow=False, text=f"Actual cutoff {actual:.2f}",
                       font={"size": 12})
    span = max(abs(rows["pred_30"] - actual).max(), 0.5) + 0.45
    fig.update_layout(height=90 + 44 * len(rows), margin={"l": 10, "r": 10, "t": 30, "b": 10},
                      xaxis_title="Forecast, 30-point scale")
    fig.update_xaxes(range=[actual - span, actual + span])
    fig.update_yaxes(categoryorder="array", categoryarray=list(reversed(labels)), showgrid=False)
    return _style(fig)


def build_year_lines(lines_df: pd.DataFrame, methods: tuple[str, ...] = ("B1", "PM")) -> go.Figure:
    """MAE by year, a few methods only, 2025 marked."""
    fig = go.Figure()
    for method in methods:
        rows = lines_df.loc[lines_df["method"] == method].sort_values("year")
        if rows.empty:
            continue
        fig.add_trace(go.Scatter(
            x=rows["year"].astype(int), y=rows["MAE"],
            # Only PM carries value labels: B1 sits within 0.05 of PM in most years and
            # two sets of labels collide; B1's values are in the hover.
            mode="lines+markers+text" if method == "PM" else "lines+markers",
            name=METHOD_LABELS[method],
            line={"color": SERIES_COLORS["PM"] if method == "PM" else _GREY, "width": 3},
            marker={"size": 9},
            text=[f"{v:.2f}" for v in rows["MAE"]] if method == "PM" else None,
            textposition="bottom right",
            hovertemplate="%{x}: %{y:.3f}<extra>" + METHOD_LABELS[method] + "</extra>",
        ))
    fig.add_vrect(x0=2024.6, x1=2025.4, fillcolor="#F2B27A", opacity=0.15, line_width=0)
    fig.add_annotation(x=2025, y=1, yref="paper", showarrow=False, yanchor="bottom",
                       text="New exam (2025)", font={"size": 12})
    fig.update_layout(height=360, margin={"l": 10, "r": 10, "t": 30, "b": 10},
                      yaxis_title="Average miss (MAE)",
                      legend={"orientation": "h", "y": -0.15, "x": 0})
    fig.update_xaxes(tickmode="array", tickvals=[2023, 2024, 2025, 2026], showgrid=False)
    return _style(fig)


def build_combo_bars(combo_df: pd.DataFrame, year: int = 2025) -> go.Figure:
    """PM vs B1 MAE per combination in one year, ordered by how much the candidate pool changed."""
    data = combo_df.loc[pd.to_numeric(combo_df["year"], errors="coerce") == year].copy()
    if data.empty:
        raise ValueError(f"No combination rows for {year}")
    shift = data.groupby("combo_group")["abs_dlogN"].first().sort_values()
    n = data.groupby("combo_group")["n"].first()
    labels = {c: f"{c}<br><span style='font-size:11px'>{int(n[c])} programs, "
                 f"|Δlog N| {shift[c]:.2f}</span>" for c in shift.index}
    fig = go.Figure()
    for method in ("B1", "PM"):
        rows = data.loc[data["method"] == method].set_index("combo_group").reindex(shift.index)
        fig.add_trace(go.Bar(
            x=[labels[c] for c in shift.index], y=rows["MAE"], name=METHOD_LABELS[method],
            marker_color=SERIES_COLORS["PM"] if method == "PM" else _GREY,
            text=[f"{v:.2f}" for v in rows["MAE"]], textposition="outside",
            hovertemplate="%{x}<br>%{y:.3f}<extra>" + METHOD_LABELS[method] + "</extra>",
        ))
    fig.update_layout(barmode="group", height=380, margin={"l": 10, "r": 10, "t": 20, "b": 10},
                      yaxis_title="Average miss (MAE)",
                      legend={"orientation": "h", "y": -0.25, "x": 0})
    fig.update_xaxes(title_text="Combinations, from smallest to largest change in candidates")
    return _style(fig)
