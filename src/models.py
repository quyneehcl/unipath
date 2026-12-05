"""Step 5b – Ridge and Hybrid Ridge (Methodology 5.3–5.5).

Owners: Quyên (Ridge: build_features, rolling_fit_predict)
        Hải Ngọc (Hybrid: dist_stats, add_eval_cols, check, main block)
Plan: doc "UniPath – Bước 5b: Phân công Ridge & Hybrid".

Inputs : data/processed/forecasts_pm.csv, percentile_tables.parquet
Output : data/processed/forecasts_ml.csv (method = Ridge / Hybrid, 2024–2026)
         reports/ml_coefs.csv (alpha + coefficients per method and test year)

Conventions (same as pm.py / baselines.py):
  err_30 = pred_30 - actual_30
  p_err  = p_t(pred) - p_t(actual), both looked up in year t's distribution (dist_id)
  Main results: is_main == 1 (108 rows for 2024–2026), test list taken from forecasts_pm.csv.
Training rule: is_main == 1 and formula_change == 0. This drops 4 training rows
  (ULIS 7220201/7220204/7220209 in 2025, UET_CN8 in 2022). OU 7220204/7220209 in 2026 also
  have formula_change == 1 but are test-only; they are reported separately (Methodology 5.3).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

if __package__:
    from src.pm import load_tables
else:
    from pm import load_tables

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
DEFAULT_PM = PROCESSED / "forecasts_pm.csv"
DEFAULT_TABLES = PROCESSED / "percentile_tables.parquet"
DEFAULT_OUT = PROCESSED / "forecasts_ml.csv"
DEFAULT_COEFS = REPORTS / "ml_coefs.csv"

TEST_YEARS = (2024, 2025, 2026)
FIRST_TRAIN_YEAR = 2022  # 2021 is only a lag year (Methodology 5.5)
ALPHAS = np.logspace(-3, 3, 13)

# Feature table columns (agreed in step 0)
FEATURE_COLUMNS = [
    "year", "program_id", "combo", "is_main", "field", "scale", "formula_change",
    "C_prev_30", "p_prev", "dMedian", "dTop10",  # + field_* one-hot columns
    "pm_pred_30", "C_30", "dC_30", "e_pm_30",
]
X_BASE = ["C_prev_30", "p_prev", "dMedian", "dTop10"]  # + field_*

OUT_COLUMNS = [
    "method", "year", "program_id", "combo", "is_main",
    "pred", "pred_30", "actual_30", "err_30", "p_err", "clamped",
    "university", "program_name", "field", "scale", "cutoff", "dist_id",
    "p_pred", "p_actual", "p_actual_clamped",
    "formula_change", "flag_cert", "combo_offset", "status",
]


# ---------------------------------------------------------------------------
# Hải Ngọc
# ---------------------------------------------------------------------------
def dist_stats(tables_path: Path = DEFAULT_TABLES) -> pd.DataFrame:
    """Median and top-10% score of every distribution, on its ORIGINAL scale.

    For each (year, dist_id): sort by p_upper ascending, then
      median = np.interp(0.5, p_upper, score), top10 = np.interp(0.1, p_upper, score).
    Returns columns: year, dist_id, median, top10.
    (Conversion to the 30-point scale happens in build_features, using scale / prev_scale.)
    """
    raise NotImplementedError


def add_eval_cols(fc: pd.DataFrame, tables: dict) -> pd.DataFrame:
    """From pred_30 add pred (= pred_30 * scale / 30, rounded to 2 dp), err_30, p_pred,
    p_actual, p_err, clamped, p_actual_clamped – same definitions as 5a. Year t's
    distribution is looked up via dist_id."""
    raise NotImplementedError


def check(fc: pd.DataFrame, pm: pd.DataFrame) -> None:
    """108 main rows for 2024–2026 per method, matching the is_main == 1 rows of
    forecasts_pm.csv on (year, program_id, combo); no NaN in METRICS."""
    raise NotImplementedError


# ---------------------------------------------------------------------------
# Quyên
# ---------------------------------------------------------------------------
FIELD_CODES = {  # one-hot column suffixes (ASCII, fixed set so every year has the same columns)
    "CNTT": "cntt", "Kỹ thuật": "ky_thuat", "Kinh doanh": "kinh_doanh",
    "Sư phạm": "su_pham", "Sức khỏe": "suc_khoe", "Ngôn ngữ": "ngon_ngu",
}
FIELD_COLS = [f"field_{c}" for c in FIELD_CODES.values()]


def _p_of(tables: dict, year: int, dist_id: str, c: float) -> float:
    """p_upper of score c in (year, dist_id), linear interpolation (decision 23/11)."""
    return tables[(int(year), str(dist_id))].score_to_p(float(c))[0]


def build_features(pm: pd.DataFrame, tables: dict | None = None,
                   stats: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per forecasts_pm.csv row (2022–2026), columns FEATURE_COLUMNS + FIELD_COLS.

    C_prev_30  = prev_cutoff * 30 / prev_scale
    p_prev     = from forecasts_pm.csv; if `tables` is given it is re-computed with np.interp on
                 (prev_year, prev_dist_id) and must match (same row PM used, incl. ok_combo_switch)
    pm_pred_30 = pred_30 (PM);  C_30 = actual_30
    dC_30      = C_30 - C_prev_30;  e_pm_30 = C_30 - pm_pred_30
    dMedian    = median(year, dist_id) * 30 / scale - median(prev_year, prev_dist_id) * 30 / prev_scale
    dTop10     = same with top10.  Both NaN until `stats` (dist_stats output) is passed.
    """
    need = ["year", "program_id", "combo", "is_main", "field", "scale", "formula_change",
            "prev_year", "prev_cutoff", "prev_scale", "p_prev", "pred_30", "actual_30",
            "dist_id", "prev_dist_id"]
    missing = set(need) - set(pm.columns)
    assert not missing, f"forecasts_pm.csv missing columns {missing}"
    unknown = set(pm["field"]) - set(FIELD_CODES)
    assert not unknown, f"unknown field values {unknown}"

    f = pm[need].copy()
    f["C_prev_30"] = f["prev_cutoff"] * 30 / f["prev_scale"]
    f["pm_pred_30"] = f["pred_30"]
    f["C_30"] = f["actual_30"]
    f["dC_30"] = f["C_30"] - f["C_prev_30"]
    f["e_pm_30"] = f["C_30"] - f["pm_pred_30"]

    if tables is not None:
        p_check = np.array([_p_of(tables, y, d, c) for y, d, c in
                            zip(f["prev_year"], f["prev_dist_id"], f["prev_cutoff"])])
        diff = np.abs(p_check - f["p_prev"].to_numpy())
        assert diff.max() < 1e-6, f"p_prev mismatch, max diff {diff.max():.2e}"

    for name, code in FIELD_CODES.items():
        f[f"field_{code}"] = (f["field"] == name).astype(int)

    if stats is None:
        f["dMedian"] = np.nan
        f["dTop10"] = np.nan
    else:
        st = stats[["year", "dist_id", "median", "top10"]]
        cur = f[["year", "dist_id"]].merge(st, on=["year", "dist_id"], how="left")
        prev = f[["prev_year", "prev_dist_id"]].merge(
            st.rename(columns={"year": "prev_year", "dist_id": "prev_dist_id"}),
            on=["prev_year", "prev_dist_id"], how="left")
        for col, out in [("median", "dMedian"), ("top10", "dTop10")]:
            f[out] = (cur[col].to_numpy() * 30 / f["scale"].to_numpy()
                      - prev[col].to_numpy() * 30 / f["prev_scale"].to_numpy())
        assert f[["dMedian", "dTop10"]].notna().all().all(), "dist_stats missing some (year, dist_id)"

    return f[FEATURE_COLUMNS + FIELD_COLS + ["prev_year", "dist_id", "prev_dist_id"]].reset_index(drop=True)


def rolling_fit_predict(feat: pd.DataFrame, X_cols: list[str], y_col: str,
                        base_col: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Expanding-window Ridge for t in TEST_YEARS.

    Train: FIRST_TRAIN_YEAR <= year <= t-1, is_main == 1, formula_change == 0.
    Test : every row of year t (main and non-main).
    Pipeline(StandardScaler, Ridge) + GridSearchCV over ALPHAS with LeaveOneGroupOut
    (groups = year), scoring = neg_mean_absolute_error.
    pred_30 = base_col + y_hat.
    Returns (predictions: year, program_id, combo, pred_30;
             coefs: test_year, alpha, one column per feature).
    """
    raise NotImplementedError


# ---------------------------------------------------------------------------
# Main (Hải Ngọc)
# ---------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description="Step 5b – Ridge and Hybrid Ridge")
    ap.add_argument("--pm", type=Path, default=DEFAULT_PM)
    ap.add_argument("--tables", type=Path, default=DEFAULT_TABLES)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--coefs", type=Path, default=DEFAULT_COEFS)
    ap.add_argument("--check", action="store_true", help="only validate an existing --out file")
    args = ap.parse_args(argv)

    pm = pd.read_csv(args.pm)
    if args.check:
        check(pd.read_csv(args.out), pm)
        return

    tables = load_tables(args.tables)
    feat = build_features(pm, tables, dist_stats(args.tables))
    x_ridge = X_BASE + FIELD_COLS

    ridge, coef_r = rolling_fit_predict(feat, x_ridge, "dC_30", "C_prev_30")
    hybrid, coef_h = rolling_fit_predict(feat, x_ridge + ["pm_pred_30"], "e_pm_30", "pm_pred_30")
    # TODO (Hải Ngọc): tag method, merge PM metadata, add_eval_cols, check, write args.out / args.coefs
    raise NotImplementedError


if __name__ == "__main__":
    main()
