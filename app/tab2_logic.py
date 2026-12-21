"""Pure evaluation-table and confidence-interval helpers for the overall-results tab."""
from __future__ import annotations

import pandas as pd

try:
    from app.ui_constants import METHOD_ORDER, format_number
except ModuleNotFoundError:  # when app/ is on sys.path
    from ui_constants import METHOD_ORDER, format_number


_FILTER_COLUMNS = ("analysis", "test_set", "subset", "period", "year", "field")
_EVAL_METRICS = ("MAE", "within05", "MAE_p", "bias")


def filter_results(
    results_df: pd.DataFrame,
    *,
    analysis: str,
    test_set: str,
    subset: str,
    period: str,
    year: str | int = "all",
    field: str = "all",
) -> pd.DataFrame:
    """Return a copy matching all six exported result dimensions."""
    missing = sorted(set(_FILTER_COLUMNS) - set(results_df.columns))
    if missing:
        raise ValueError(f"results_df is missing filter column(s): {', '.join(missing)}")

    selections = {
        "analysis": analysis,
        "test_set": test_set,
        "subset": subset,
        "period": period,
        "year": str(year),
        "field": str(field),
    }
    mask = pd.Series(True, index=results_df.index)
    for column, value in selections.items():
        mask &= results_df[column].astype("string").eq(str(value))
    return results_df.loc[mask].copy()


def check_rq3_equal_n(
    rq3_df: pd.DataFrame,
    *,
    methods: tuple[str, ...] = METHOD_ORDER,
) -> str | None:
    """Block RQ3 when any represented metric lacks a method or has unequal sample sizes."""
    required = {"method", "metric", "n"}
    missing_columns = sorted(required - set(rq3_df.columns))
    if missing_columns:
        raise ValueError(f"rq3_df is missing column(s): {', '.join(missing_columns)}")

    method_rows = rq3_df.loc[rq3_df["method"].isin(methods)]
    for metric in method_rows["metric"].dropna().drop_duplicates():
        metric_rows = method_rows.loc[method_rows["metric"] == metric]
        missing_methods = [
            method for method in methods
            if metric_rows.loc[metric_rows["method"] == method].empty
        ]
        if missing_methods:
            return (
                f"RQ3 rendering blocked: metric '{metric}' is missing method row(s): "
                f"{', '.join(missing_methods)}."
            )

        sample_sizes: dict[str, int | float] = {}
        invalid_methods = []
        for method in methods:
            values = pd.to_numeric(
                metric_rows.loc[metric_rows["method"] == method, "n"], errors="coerce"
            ).dropna().unique()
            if len(values) != 1:
                invalid_methods.append(method)
            else:
                sample_sizes[method] = values[0]
        if invalid_methods:
            return (
                f"RQ3 rendering blocked: metric '{metric}' has missing or ambiguous n for: "
                f"{', '.join(invalid_methods)}."
            )
        if len(set(sample_sizes.values())) != 1:
            details = ", ".join(f"{method}={sample_sizes[method]:g}" for method in methods)
            return (
                f"RQ3 rendering blocked: sample sizes differ for metric '{metric}': "
                f"{details}."
            )
    return None


def _format_cell(value: object, sample_size: object, *, metric: str) -> str:
    if pd.isna(value):
        return "N/A"
    number = float(value)
    formatted = (
        f"{number:.1%}" if metric == "within05" else format_number(number, digits=3)
    )
    if pd.isna(sample_size):
        return f"{formatted} (n unavailable)"
    n = float(sample_size)
    n_text = str(int(n)) if n.is_integer() else f"{n:g}"
    return f"{formatted} (n={n_text})"


def build_eval_table(
    df: pd.DataFrame,
    *,
    methods: tuple[str, ...],
) -> pd.DataFrame:
    """Format point estimates and show each metric's own sample size in its cell."""
    required = {"method", "metric", "value", "n", "ci_lo"}
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"df is missing evaluation column(s): {', '.join(missing)}")

    points = df.loc[
        df["ci_lo"].isna()
        & df["method"].isin(methods)
        & df["metric"].isin(_EVAL_METRICS)
    ]
    if points.duplicated(["method", "metric"]).any():
        raise ValueError("df contains duplicate point estimates for a method and metric")

    rows = []
    for method in methods:
        method_rows = points.loc[points["method"] == method].set_index("metric")
        row: dict[str, str] = {"method": method}
        for metric in _EVAL_METRICS:
            if metric in method_rows.index:
                estimate = method_rows.loc[metric]
                row[metric] = _format_cell(
                    estimate["value"], estimate["n"], metric=metric
                )
            else:
                row[metric] = "N/A"
        rows.append(row)
    return pd.DataFrame(rows, columns=["method", *_EVAL_METRICS])


def extract_diff_ci(df: pd.DataFrame) -> pd.DataFrame:
    """Keep confidence intervals for the main program and university-cluster analyses."""
    required = {"analysis", "subset", "metric", "ci_lo"}
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"df is missing CI column(s): {', '.join(missing)}")

    main_program = df["analysis"].eq("main") & df["subset"].eq("all")
    university_sensitivity = (
        df["analysis"].eq("sensitivity") & df["subset"].eq("cluster_university")
    )
    mask = (
        df["metric"].eq("diff_MAE")
        & df["ci_lo"].notna()
        & (main_program | university_sensitivity)
    )
    return df.loc[mask].copy()


def rq2_mae_lines(
    rq2_mae_df: pd.DataFrame,
    results_df: pd.DataFrame | None = None,
    *,
    include_ml: bool = False,
) -> pd.DataFrame:
    """Return stored yearly MAE points, optionally adding yearly Ridge/Hybrid RQ3 results."""
    required = {"year", "method", "MAE"}
    missing = sorted(required - set(rq2_mae_df.columns))
    if missing:
        raise ValueError(f"rq2_mae_df is missing column(s): {', '.join(missing)}")

    base_mask = rq2_mae_df["method"].isin(("B1", "PM"))
    if "ci_lo" in rq2_mae_df.columns:
        base_mask &= rq2_mae_df["ci_lo"].isna()
    base = rq2_mae_df.loc[base_mask].copy()
    base["year"] = pd.to_numeric(base["year"], errors="coerce")
    base["MAE"] = pd.to_numeric(base["MAE"], errors="coerce")
    base = base.loc[base["year"].between(2023, 2026), ["year", "method", "MAE"]]
    base["year"] = base["year"].astype(int)
    frames = [base]

    if include_ml:
        if results_df is None:
            raise ValueError("results_df is required when include_ml=True")
        result_columns = {
            "analysis", "test_set", "subset", "period", "year", "field", "method",
            "metric", "value", "ci_lo",
        }
        missing = sorted(result_columns - set(results_df.columns))
        if missing:
            raise ValueError(f"results_df is missing RQ2 overlay column(s): {', '.join(missing)}")
        result_years = pd.to_numeric(results_df["year"], errors="coerce")
        ml_mask = (
            results_df["analysis"].eq("main")
            & results_df["test_set"].eq("RQ3")
            & results_df["subset"].eq("all")
            & results_df["period"].eq("2024-2026")
            & results_df["field"].eq("all")
            & results_df["method"].isin(("Ridge", "Hybrid"))
            & results_df["metric"].eq("MAE")
            & results_df["ci_lo"].isna()
            & result_years.between(2024, 2026)
        )
        ml = results_df.loc[ml_mask, ["year", "method", "value"]].copy()
        ml = ml.rename(columns={"value": "MAE"})
        ml["year"] = pd.to_numeric(ml["year"], errors="coerce").astype(int)
        ml["MAE"] = pd.to_numeric(ml["MAE"], errors="coerce")
        frames.append(ml)

    lines = pd.concat(frames, ignore_index=True)
    if lines.duplicated(["year", "method"]).any():
        raise ValueError("RQ2 MAE data contains duplicate yearly method estimates")
    method_order = {method: index for index, method in enumerate(METHOD_ORDER)}
    lines["_method_order"] = lines["method"].map(method_order)
    return (
        lines.sort_values(["year", "_method_order"], kind="stable")
        .drop(columns="_method_order")
        .reset_index(drop=True)
    )


def rq2_mae_diff(rq2_mae_df: pd.DataFrame) -> pd.DataFrame:
    """Return only stored PM-B1 yearly differences with both bootstrap interval bounds."""
    required = {"method", "ci_lo", "ci_hi"}
    missing = sorted(required - set(rq2_mae_df.columns))
    if missing:
        raise ValueError(f"rq2_mae_df is missing CI column(s): {', '.join(missing)}")
    return rq2_mae_df.loc[
        rq2_mae_df["method"].eq("PM-B1")
        & rq2_mae_df["ci_lo"].notna()
        & rq2_mae_df["ci_hi"].notna()
    ].copy()


def rq2_slopes(rq2_reg_df: pd.DataFrame) -> pd.DataFrame:
    """Label only full-sample 2025 stored slopes with four groups and adequate x-range."""
    required = {"sample", "method", "year", "n_groups", "x_range", "slope", "intercept"}
    missing = sorted(required - set(rq2_reg_df.columns))
    if missing:
        raise ValueError(f"rq2_reg_df is missing slope column(s): {', '.join(missing)}")

    slopes = rq2_reg_df.copy()
    year = pd.to_numeric(slopes["year"], errors="coerce")
    groups = pd.to_numeric(slopes["n_groups"], errors="coerce")
    x_range = pd.to_numeric(slopes["x_range"], errors="coerce")
    slopes["interpretable"] = (
        slopes["sample"].eq("all")
        & year.eq(2025)
        & groups.eq(4)
        & x_range.ge(0.05)
    )
    return slopes
