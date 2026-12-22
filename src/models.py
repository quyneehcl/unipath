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
    t = pd.read_parquet(tables_path)
    rows = []
    for (y, d), g in t.groupby(["year", "dist_id"]):
        g = g.sort_values("p_upper")
        p, s = g["p_upper"].to_numpy(float), g["score"].to_numpy(float)
        rows.append({"year": y, "dist_id": d,
                     "median": np.interp(0.5, p, s),
                     "top10": np.interp(0.1, p, s)})
    return pd.DataFrame(rows)


def add_eval_cols(fc, tables):
    out = fc.copy()
    pred, p_pred, p_act, clamp, act_clamp = [], [], [], [], []
    for r in out.itertuples(index=False):
        d = tables[(r.year, r.dist_id)]
        pr = round(r.pred_30 * r.scale / 30, 2)
        pp, c1 = d.score_to_p(pr)
        pa, c2 = d.score_to_p(r.cutoff)
        pred.append(pr); p_pred.append(pp); p_act.append(pa)
        clamp.append(int(c1)); act_clamp.append(int(c2))
    out["pred"] = pred
    # pred_30 from the rounded pred, as in pm.py / baselines.py, so err_30 and p_err use the same forecast
    out["pred_30"] = out["pred"] * 30 / out["scale"]
    out["p_pred"] = np.round(p_pred, 6)
    out["p_actual"] = np.round(p_act, 6)
    out["p_err"] = out["p_pred"] - out["p_actual"]
    out["err_30"] = out["pred_30"] - out["actual_30"]
    out["clamped"] = clamp
    out["p_actual_clamped"] = act_clamp
    return out


def check(fc: pd.DataFrame, pm: pd.DataFrame) -> None:
    """Kiểm tra forecasts_ml.csv: 108 dòng chính 2024–2026 mỗi method, khớp PM,
    không NaN, dấu err_30 và p_err đúng."""
    keys = ["year", "program_id", "combo"]
    metrics = ["pred_30", "actual_30", "err_30", "p_err"]
    tol = 1e-3

    pm_main = pm.loc[(pm["is_main"] == 1) & pm["year"].isin(TEST_YEARS),
                     keys + ["actual_30"]]
    if len(pm_main) != 108:
        raise AssertionError(f"PM có {len(pm_main)} dòng chính 2024–2026, kỳ vọng 108")
        
    expected = {"Ridge", "Hybrid"}
    actual = set(fc["method"].dropna())
    if fc["method"].isna().any() or actual != expected:
        raise AssertionError(f"Expected {expected} with no missing labels, got {actual}")

    for method, sub in fc.groupby("method"):
        main = sub[(sub["is_main"] == 1) & sub["year"].isin(TEST_YEARS)]

        if len(main) != 108:
            raise AssertionError(f"{method}: {len(main)} dòng chính, kỳ vọng 108")
        if main.duplicated(keys).any():
            raise AssertionError(f"{method}: trùng (year, program_id, combo)")

        m = main.merge(pm_main, on=keys, suffixes=("", "_pm"),
                       how="outer", indicator=True, validate="one_to_one")
        if not (m["_merge"] == "both").all():
            raise AssertionError(f"{method}: dòng chính không khớp forecasts_pm.csv")
        if (m["actual_30"] - m["actual_30_pm"]).abs().max() > tol:
            raise AssertionError(f"{method}: actual_30 khác forecasts_pm.csv")

        if main[metrics].isna().any().any():
            missing = main[metrics].isna().sum()
            raise AssertionError(f"{method}: NaN ở\n{missing[missing > 0]}")

        if (main["err_30"] - (main["pred_30"] - main["actual_30"])).abs().max() > tol:
            raise AssertionError(f"{method}: err_30 != pred_30 - actual_30")

        # p_upper giảm khi điểm tăng: pred > cutoff thì p_err < 0 và ngược lại.
        # Bỏ qua dòng bị clamp, vì khi đó p không còn phản ánh đúng điểm.
        ok = (main["clamped"] == 0) & (main["p_actual_clamped"] == 0)
        above = ok & (main["pred"] > main["cutoff"])
        below = ok & (main["pred"] < main["cutoff"])
        if (main.loc[above, "p_err"] > 1e-9).any():
            raise AssertionError(f"{method}: pred > cutoff nhưng p_err > 0")
        if (main.loc[below, "p_err"] < -1e-9).any():
            raise AssertionError(f"{method}: pred < cutoff nhưng p_err < 0")

    print("check: tất cả kiểm tra đạt")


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


def train_mask(feat: pd.DataFrame, t: int) -> pd.Series:
    """Training rows for test year t: FIRST_TRAIN_YEAR..t-1, main rows, no formula change."""
    return (feat["year"].between(FIRST_TRAIN_YEAR, t - 1)
            & (feat["is_main"] == 1) & (feat["formula_change"] == 0))


def rolling_fit_predict(feat: pd.DataFrame, X_cols: list[str], y_col: str,
                        base_col: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Expanding-window Ridge for t in TEST_YEARS.

    Train: FIRST_TRAIN_YEAR <= year <= t-1, is_main == 1, formula_change == 0.
    Test : every row of year t (main and non-main).
    Pipeline(StandardScaler, Ridge) + GridSearchCV over ALPHAS with LeaveOneGroupOut
    (groups = year, so the scaler is re-fit inside every fold), scoring = neg MAE.
    pred_30 = base_col + y_hat.
    Returns (predictions: year, program_id, combo, pred_30;
             coefs: test_year, n_train, alpha, cv_mae, intercept, one column per feature
             (coefficients on standardised features)).
    """
    from sklearn.linear_model import Ridge
    from sklearn.model_selection import GridSearchCV, LeaveOneGroupOut
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler

    keys = ["year", "program_id", "combo"]
    preds, coefs = [], []
    for t in TEST_YEARS:
        tr = feat[train_mask(feat, t)]
        te = feat[feat["year"] == t]
        assert tr[X_cols + [y_col]].notna().all().all(), f"{t}: NaN in training data"
        assert te[X_cols + [base_col]].notna().all().all(), f"{t}: NaN in test features"

        pipe = Pipeline([("sc", StandardScaler()), ("r", Ridge())])
        gs = GridSearchCV(pipe, {"r__alpha": ALPHAS}, cv=LeaveOneGroupOut(),
                          scoring="neg_mean_absolute_error")
        gs.fit(tr[X_cols], tr[y_col], groups=tr["year"])

        out = te[keys].copy()
        out["pred_30"] = te[base_col].to_numpy() + gs.predict(te[X_cols])
        preds.append(out)

        r = gs.best_estimator_.named_steps["r"]
        coefs.append({"test_year": t, "n_train": len(tr),
                      "alpha": gs.best_params_["r__alpha"], "cv_mae": -gs.best_score_,
                      "intercept": r.intercept_, **dict(zip(X_cols, r.coef_))})
    return pd.concat(preds, ignore_index=True), pd.DataFrame(coefs)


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

    pm = pd.read_csv(args.pm, encoding="utf-8-sig")
    if args.check:
        check(pd.read_csv(args.out, encoding="utf-8-sig"), pm)
        return

    tables = load_tables(args.tables)
    feat = build_features(pm, tables, dist_stats(args.tables))
    x_ridge = X_BASE + FIELD_COLS

    ridge, coef_r = rolling_fit_predict(feat, x_ridge, "dC_30", "C_prev_30")
    hybrid, coef_h = rolling_fit_predict(feat, x_ridge + ["pm_pred_30"], "e_pm_30", "pm_pred_30")

    keys = ["year", "program_id", "combo"]
    meta_cols = ["university", "program_name", "field", "scale", "cutoff", "dist_id",
                 "is_main", "formula_change", "flag_cert", "combo_offset", "actual_30"]
    required = [c for c in meta_cols if c != "combo_offset"]  # combo_offset trống ở dòng chính
    meta = pm.loc[pm["year"].isin(TEST_YEARS), keys + meta_cols].copy()
    meta["combo_offset"] = meta["combo_offset"].fillna("")

    frames = []
    for method, preds in (("Ridge", ridge), ("Hybrid", hybrid)):
        f = preds.merge(meta, on=keys, how="left", validate="one_to_one")
        if f[required].isna().any().any():
            raise AssertionError(f"{method}: thiếu metadata sau khi ghép với forecasts_pm.csv")
        f.insert(0, "method", method)
        f = add_eval_cols(f, tables)
        f["status"] = np.where(f["clamped"] == 1, "clamped", "ok")
        frames.append(f)

    out = pd.concat(frames, ignore_index=True).reindex(columns=OUT_COLUMNS)
    out = out.sort_values(["method", "year", "program_id", "combo"],
                          ascending=[False, True, True, True], kind="stable").reset_index(drop=True)

    check(out, pm)

    coefs = pd.concat([coef_r.assign(method="Ridge"), coef_h.assign(method="Hybrid")],
                      ignore_index=True)
    coefs = coefs[["method"] + [c for c in coefs.columns if c != "method"]]

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.coefs.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.out, index=False, encoding="utf-8-sig")
    coefs.to_csv(args.coefs, index=False, encoding="utf-8-sig")

    print(f"wrote {args.out} ({len(out)} rows)")
    print(f"wrote {args.coefs} ({len(coefs)} rows)")
    main_rows = out[out["is_main"] == 1]
    print("MAE (30-pt, main rows) by method and year:")
    print(main_rows.groupby(["method", "year"])["err_30"]
          .apply(lambda e: round(e.abs().mean(), 3)).unstack().to_string())


if __name__ == "__main__":
    main()
