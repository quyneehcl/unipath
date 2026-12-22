"""
Step 7a – RQ1: Does Percentile Mapping beat raw-score baselines? (Methodology 7.1)

PM vs B1 (last year's cutoff) and B2 (mean of the last two years) on the same 144 main rows,
test years 2023–2026. Writes the tables notebooks/7a_rq1.ipynb reads; the notebook draws the
figures. Point metrics and the pre-planned bootstraps come from reports/results.csv (step 6);
this script adds only what results.csv does not hold.

Inputs:
  reports/results.csv
  data/processed/forecasts_pm.csv
  data/processed/forecasts_baseline.csv
Outputs (reports/):
  rq1_summary.csv        – RQ1 main rows of results.csv: point metrics by period and test year,
                           bootstrap CIs for MAE and PM − B1 / PM − B2 (section 1, 2)
  rq1_ci.csv             – paired cluster bootstrap CIs for MAE (n = 144) and MAE_p (n = 142):
                           each method and PM − B1 / PM − B2 (section 1; MAE_p CIs are not in results.csv)
  rq1_head_to_head.csv   – per year: in how many programs PM's |error| is smaller than B1 / B2 (section 2)
  rq1_by_field.csv       – MAE, within05, bias by field × period × method, with the field's
                           percentile stability (mean |p_shift|, median p_prev) (section 3)
  rq1_forest_field.csv   – PM − B1 / PM − B2 MAE by field with a bootstrap CI over the field's
                           6 programs (section 3; descriptive, not a test)
  rq1_robustness.csv     – MAE and PM − baseline CIs: main, the pre-planned robustness subsets
                           and the added drop_formula_change check (section 4)
  rq1_stability_rows.csv – one row per test row (142, MAE_p rule): |p_shift|, position band,
                           stability terciles, every method's |error| (section 5)
  rq1_stability.csv      – MAE and PM win rates by position band, |p_shift| tercile, half within
                           band, and last year's |p_shift| tercile (section 5)
  rq1_stability_rho.csv  – Spearman correlations of |p_shift|, with cluster bootstrap CIs (section 5)

Every file has an `n` column (rows behind each line; for rq1_stability_rows, rows in the file)
and a `source` column naming the input file(s) it was computed from.

Run from the repo root:  python src/rq1.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import evaluate as ev  # noqa: E402  (same bootstrap, seed and test set as step 6)

PROC = ROOT / "data" / "processed"
OUT = ROOT / "reports"
METHODS = ["B1", "B2", "PM"]
KEYS = ["year", "program_id", "combo"]
FIRST, LAST = 2023, 2026
N_TEST = 144
BAND_LABELS = ["top 0.5%", "top 0.5–4%", "below top 4%"]
TERCILES = ["stable", "middle", "unstable"]

# `source` column of each output: the input file(s) its numbers come from
SRC_RESULTS = "reports/results.csv"
SRC_FORECASTS = "data/processed/forecasts_pm.csv + forecasts_baseline.csv"


# ---------- 0. Inputs and the row-level test set ----------
def load():
    res = pd.read_csv(OUT / "results.csv", encoding="utf-8-sig", dtype={"year": str})
    pm = pd.read_csv(PROC / "forecasts_pm.csv", encoding="utf-8-sig")
    bl = pd.read_csv(PROC / "forecasts_baseline.csv", encoding="utf-8-sig")

    # RQ1 results only; "2024-2024" is an RQ3-only period split
    r1 = res[(res.test_set == "RQ1") & (res.period != "2024-2024")]

    # Main rows 2023–2026 from PM, every method joined to the same rows
    test = pm.loc[(pm.is_main == 1) & pm.year.between(FIRST, LAST), KEYS]
    rows = test.merge(pd.concat([pm, bl]), on=KEYS)
    rows = rows[rows.method.isin(METHODS)].reset_index(drop=True)
    rows["abs_err"] = rows.err_30.abs()

    assert len(test) == N_TEST, len(test)
    assert rows.groupby("method").size().eq(N_TEST).all()
    assert not rows.duplicated(["method"] + KEYS).any()
    main_mae = (r1.query("analysis == 'main' and year == 'all' and period == '2023-2026' "
                         "and metric == 'MAE' and ci_lo.isna()").set_index("method")["value"])
    recomputed = rows.groupby("method")["abs_err"].mean()
    assert np.allclose(main_mae[METHODS], recomputed[METHODS], atol=1e-6), \
        "results.csv disagrees with forecast files"
    return r1, pm, rows


# ---------- 1–2. Main comparison and by test year ----------
def summary(r1: pd.DataFrame) -> pd.DataFrame:
    s = r1[(r1.analysis == "main") & (r1.subset == "all") & (r1.field == "all")]
    assert (s.loc[(s.year == "all") & (s.period == "2023-2026") & (s.metric == "MAE"), "n"] == N_TEST).all()
    assert (s.loc[s.year.isin(["2023", "2024", "2025", "2026"]) & (s.metric == "MAE"), "n"] == 36).all()
    return s.reset_index(drop=True)


def cluster_boot(scored: pd.DataFrame, col: str, n_boot=ev.N_BOOT, seed=ev.SEED) -> pd.DataFrame:
    """Paired cluster bootstrap by program of the mean of `col` (|err_30| or |p_err|), the same
    resampling as evaluate.bootstrap: each draw takes 36 programs with replacement, all their rows,
    the same draw for every method. Rows with NaN in `col` are left out (the MAE_p rule)."""
    w_ = scored.pivot(index=KEYS, columns="method", values=col)[METHODS].dropna()
    codes, progs = pd.factorize(w_.index.get_level_values("program_id"))
    C = len(progs)
    sums = np.zeros((C, len(METHODS)))
    np.add.at(sums, codes, w_.to_numpy())
    counts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    w = np.stack([np.bincount(rng.integers(0, C, C), minlength=C) for _ in range(n_boot)])
    boot = (w @ sums) / (w @ counts)[:, None]
    point = sums.sum(0) / counts.sum()
    i = {m: k for k, m in enumerate(METHODS)}
    out = []
    for m in METHODS:
        lo, hi = np.quantile(boot[:, i[m]], [0.025, 0.975])
        out.append({"method": m, "value": point[i[m]], "ci_lo": lo, "ci_hi": hi})
    for o in ["B1", "B2"]:
        d = boot[:, i["PM"]] - boot[:, i[o]]
        lo, hi = np.quantile(d, [0.025, 0.975])
        out.append({"method": f"PM - {o}", "value": point[i["PM"]] - point[i[o]],
                    "ci_lo": lo, "ci_hi": hi, "significant": int(hi < 0 or lo > 0)})
    return pd.DataFrame(out).assign(n=len(w_), n_programs=C)


def ci_table(r1: pd.DataFrame) -> pd.DataFrame:
    """MAE and MAE_p CIs for the main comparison. The MAE part must reproduce results.csv."""
    scored = ev.load_scored("RQ1", processed=PROC)
    scored["abs_err"] = scored.err_30.abs()
    scored["abs_p_err"] = scored.p_err.abs().where(scored.p_actual_clamped == 0)
    mae = cluster_boot(scored, "abs_err").assign(metric="MAE")
    mae_p = cluster_boot(scored, "abs_p_err").assign(metric="MAE_p")
    mae.loc[mae.method.str.contains("-"), "metric"] = "diff_MAE"
    mae_p.loc[mae_p.method.str.contains("-"), "metric"] = "diff_MAE_p"
    assert (mae.n == N_TEST).all() and (mae_p.n == N_TEST - 2).all() and (mae_p.n_programs == 36).all()

    ref = (r1[(r1.analysis == "main") & (r1.subset == "all") & (r1.field == "all") & (r1.year == "all")
              & (r1.period == "2023-2026") & r1.ci_lo.notna()].set_index(["metric", "method"]))
    again = mae.set_index(["metric", "method"]).loc[ref.index, ["value", "ci_lo", "ci_hi"]]
    assert np.allclose(again.to_numpy(float), ref[["value", "ci_lo", "ci_hi"]].to_numpy(float), atol=1e-6), \
        "MAE bootstrap does not reproduce results.csv"
    pts = r1[(r1.analysis == "main") & (r1.subset == "all") & (r1.field == "all") & (r1.year == "all")
             & (r1.period == "2023-2026") & (r1.metric == "MAE_p") & r1.ci_lo.isna()].set_index("method")
    assert np.allclose(mae_p.set_index("method").loc[METHODS, "value"], pts.loc[METHODS, "value"], atol=1e-6)

    out = pd.concat([mae, mae_p], ignore_index=True)
    return out[["metric", "method", "value", "ci_lo", "ci_hi", "significant", "n", "n_programs"]]


def forest_field() -> pd.DataFrame:
    """PM − B1 / PM − B2 MAE per field, 2023–2026, bootstrap over the field's 6 programs.
    Descriptive (24 rows per field): the CIs show how uncertain each field's gap is, not a test."""
    scored = ev.load_scored("RQ1", processed=PROC)
    out = []
    for f, g in scored.groupby("field"):
        b = ev.bootstrap(g, "RQ1", analysis="by_field", subset=f)
        assert b.attrs["n_clusters"] == 6 and (b.n == 24).all(), f
        out.append(b[b.metric == "diff_MAE"].assign(field=f))
    t = pd.concat(out, ignore_index=True)
    assert len(t) == 12
    return t[["field", "method", "value", "ci_lo", "ci_hi", "n"]]  # no "significant": 6 clusters, descriptive


def head_to_head(rows: pd.DataFrame) -> pd.DataFrame:
    w = rows.pivot_table(index=["year", "program_id"], columns="method", values="abs_err")
    assert w.notna().all().all() and len(w) == N_TEST
    out = []
    for other in ["B1", "B2"]:
        d = w["PM"] - w[other]
        t = pd.DataFrame({"pm_better": d.lt(-1e-9), "tie": d.abs().le(1e-9),
                          "pm_worse": d.gt(1e-9)}).groupby(level="year").sum()
        t.loc["all"] = t.sum()
        out.append(t.assign(opponent=other).rename_axis("year").reset_index())
    t = pd.concat(out)
    t["n"] = t.pm_better + t.tie + t.pm_worse
    return t[["opponent", "year", "pm_better", "tie", "pm_worse", "n"]]


# ---------- 3. By field ----------
def by_field(r1: pd.DataFrame, rows: pd.DataFrame) -> pd.DataFrame:
    bf = r1[(r1.analysis == "by_field") & (r1.year == "all") & r1.ci_lo.isna()
            & r1.metric.isin(["MAE", "within05", "bias"])]
    t = bf.pivot_table(index=["field", "period", "method"], columns="metric",
                       values="value").reset_index()
    n = bf[bf.metric == "MAE"][["field", "period", "method", "n"]]
    t = t.merge(n, on=["field", "period", "method"], validate="one_to_one")
    assert t.field.nunique() == 6
    assert (t.loc[t.period == "2023-2026", "n"] == 24).all()

    # Percentile stability of each field's cutoffs (PM rows), in percentile points
    pmt = rows[rows.method == "PM"]
    stab = pmt.groupby("field").agg(mean_abs_p_shift=("p_shift", lambda s: 100 * s.abs().mean()),
                                    median_p_prev=("p_prev", lambda s: 100 * s.median()))
    t = t.merge(stab.reset_index(), on="field", how="left", validate="many_to_one")
    return t[["field", "period", "method", "n", "MAE", "within05", "bias",
              "mean_abs_p_shift", "median_p_prev"]]


# ---------- 4. Robustness ----------
def robustness(r1: pd.DataFrame) -> pd.DataFrame:
    scored = ev.load_scored("RQ1", processed=PROC)
    assert (scored.method == "PM").sum() == N_TEST
    boot = lambda mask, name: ev.bootstrap(scored[mask], "RQ1", analysis="robustness", subset=name)

    CIS = ["value", "ci_lo", "ci_hi"]
    rb = r1[(r1.analysis == "robustness") & (r1.year == "all") & r1.ci_lo.notna()]
    assert set(rb.period) == {"2023-2026"}
    # evaluate.bootstrap must reproduce results.csv (rounded to 6 decimals there)
    ref = rb[rb.subset == "drop_flag_cert2"].set_index(["metric", "method"])[CIS]
    again = boot(scored.flag_cert != 2, "drop_flag_cert2").set_index(["metric", "method"]).loc[ref.index, CIS]
    assert np.allclose(again.to_numpy(float), ref.to_numpy(float), atol=1e-6), \
        "bootstrap does not reproduce results.csv"

    # Added check (not pre-planned): drop the 5 formula-change rows
    extra = boot(scored.formula_change == 0, "drop_formula_change").round(6)

    main_ci = r1[(r1.analysis == "main") & (r1.subset == "all") & (r1.field == "all")
                 & (r1.year == "all") & (r1.period == "2023-2026") & r1.ci_lo.notna()]
    out = pd.concat([main_ci.assign(subset="main"), rb, extra], ignore_index=True)
    out = out[out.metric.isin(["MAE", "diff_MAE"])]
    out["pre_planned"] = (out.subset != "drop_formula_change").astype(int)
    order = {"main": 0, "drop_flag_cert2": 1, "drop_composite2026": 2, "drop_formula_change": 3}
    out = out.sort_values(["subset", "metric", "method"], key=lambda c: c.map(order) if c.name == "subset" else c)
    assert set(out.subset) == set(order)
    return out[["subset", "pre_planned", "metric", "method", "value", "ci_lo", "ci_hi",
                "significant", "n"]].reset_index(drop=True)


# ---------- 5. Percentile stability ----------
def terciles(s: pd.Series) -> pd.Categorical:
    """Split into three equal-sized groups, the same on every machine.

    With 142 rows both cut points fall exactly on an observation, so pd.qcut assigns that row by
    floating-point noise (it differed between computers). Values and cut points are rounded first;
    a value equal to a cut point goes to the upper group.
    """
    v = s.round(6)
    lo, hi = s.quantile([1 / 3, 2 / 3]).round(6)
    return pd.cut(v, [-np.inf, lo, hi, np.inf], labels=TERCILES, right=False)


def stability_rows(pm: pd.DataFrame, rows: pd.DataFrame) -> pd.DataFrame:
    st = (rows.pivot_table(index=KEYS, columns="method", values="abs_err")[METHODS].reset_index()
              .merge(pm[KEYS + ["university", "field", "p_prev", "p_shift", "p_err", "p_actual_clamped"]],
                     on=KEYS))
    assert len(st) == N_TEST
    # PM keeps p_prev, so its percentile error is exactly −p_shift
    assert np.corrcoef(st.p_err, -st.p_shift)[0, 1] > 0.9999

    # Same rule as MAE_p: drop the 2 rows whose actual cutoff is above the top exam score
    st = st[st.p_actual_clamped == 0].drop(columns=["p_err", "p_actual_clamped"]).reset_index(drop=True)
    st["abs_shift"] = 100 * st.p_shift.abs()          # percentile points
    st["adv_B1"] = st.B1 - st.PM                      # > 0: PM closer than B1
    st["adv_B2"] = st.B2 - st.PM
    assert len(st) == N_TEST - 2

    # Position of the cutoff (last year's percentile) and stability terciles
    st["band"] = pd.cut(100 * st.p_prev, [0, 0.5, 4, 100], labels=BAND_LABELS)
    assert st.band.notna().all()
    st["tercile"] = terciles(st.abs_shift)
    st["half_in_band"] = st.groupby("band", observed=True).abs_shift.transform(
        lambda s: np.where(s <= s.median(), "more stable half", "less stable half"))

    # Can stability be known in advance? Last year's |p_shift| of the same program
    allpm = pm[pm.is_main == 1].sort_values(["program_id", "year"]).copy()
    allpm["abs_shift_lag"] = 100 * allpm.groupby("program_id")["p_shift"].shift().abs()
    allpm["year_lag"] = allpm.groupby("program_id")["year"].shift()
    lag = allpm.loc[allpm.year_lag == allpm.year - 1, KEYS + ["abs_shift_lag"]]
    n_before = len(st)
    st = st.merge(lag, on=KEYS, how="left", validate="one_to_one")
    assert len(st) == n_before and st.abs_shift_lag.notna().all(), "a test row has no t-1 shift"
    st["lag_tercile"] = terciles(st.abs_shift_lag)
    return st


def stability_tables(st: pd.DataFrame) -> pd.DataFrame:
    def agg(g):
        return pd.Series({
            "n": len(g),
            "abs_shift_from": g.abs_shift.min(), "abs_shift_to": g.abs_shift.max(),
            "mean_abs_shift": g.abs_shift.mean(),
            "pts_per_pct_pt": (g.PM / g.abs_shift).median(),
            "B1": g.B1.mean(), "B2": g.B2.mean(), "PM": g.PM.mean(),
            "PM_beats_B1": 100 * (g.adv_B1 > 0).mean(),
            "PM_beats_B2": 100 * (g.adv_B2 > 0).mean(),
        })

    out = []
    for grouping, by in [("band", ["band"]), ("tercile", ["tercile"]),
                         ("band_half", ["band", "half_in_band"]), ("lag_tercile", ["lag_tercile"])]:
        t = st.groupby(by, observed=True).apply(agg, include_groups=False).reset_index()
        t.insert(0, "grouping", grouping)
        t["group"] = t[by[0]].astype(str)
        t["subgroup"] = t[by[1]] if len(by) > 1 else ""
        out.append(t.drop(columns=by))
    cols = ["grouping", "group", "subgroup", "n", "abs_shift_from", "abs_shift_to", "mean_abs_shift",
            "pts_per_pct_pt", "B1", "B2", "PM", "PM_beats_B1", "PM_beats_B2"]
    t = pd.concat(out, ignore_index=True)[cols]
    t["n"] = t["n"].astype(int)
    return t


def cluster_boot_rho(df, x, y, n_boot=ev.N_BOOT, seed=ev.SEED):
    """Spearman rho with a cluster bootstrap CI by program (rows of one program are not independent)."""
    codes, progs = pd.factorize(df.program_id)
    rng = np.random.default_rng(seed)
    idx_by_prog = [np.flatnonzero(codes == c) for c in range(len(progs))]
    xs, ys = df[x].to_numpy(), df[y].to_numpy()
    boot = []
    for _ in range(n_boot):
        take = np.concatenate([idx_by_prog[c] for c in rng.integers(0, len(progs), len(progs))])
        boot.append(spearmanr(xs[take], ys[take]).statistic)
    return spearmanr(xs, ys).statistic, *np.quantile(boot, [0.025, 0.975])


def stability_rho(st: pd.DataFrame) -> pd.DataFrame:
    out = []
    for y, label in [("PM", "|PM error|"), ("adv_B1", "PM advantage over B1"),
                     ("adv_B2", "PM advantage over B2")]:
        rho, lo, hi = cluster_boot_rho(st, "abs_shift", y)
        out.append({"x": "|p_shift|", "y": label, "rho": rho, "ci_lo": lo, "ci_hi": hi, "n": len(st)})
    # Descriptive, no CI: stability vs position, and this year's vs last year's stability
    out.append({"x": "p_prev", "y": "|p_shift|", "n": len(st),
                "rho": spearmanr(st.p_prev, st.abs_shift).statistic})
    out.append({"x": "last year's |p_shift|", "y": "|p_shift|", "n": len(st),
                "rho": spearmanr(st.abs_shift, st.abs_shift_lag).statistic})
    return pd.DataFrame(out)[["x", "y", "rho", "ci_lo", "ci_hi", "n"]]


def main():
    r1, pm, rows = load()
    st = stability_rows(pm, rows)
    tables = {  # name: (table, source)
        "rq1_summary.csv": (summary(r1), SRC_RESULTS),
        "rq1_ci.csv": (ci_table(r1), SRC_FORECASTS),
        "rq1_head_to_head.csv": (head_to_head(rows), SRC_FORECASTS),
        "rq1_by_field.csv": (by_field(r1, rows), SRC_RESULTS + " (stability: forecasts_pm.csv)"),
        "rq1_forest_field.csv": (forest_field(), SRC_FORECASTS),
        "rq1_robustness.csv": (robustness(r1), SRC_RESULTS + " (drop_formula_change: " + SRC_FORECASTS + ")"),
        "rq1_stability_rows.csv": (st.assign(n=len(st)), SRC_FORECASTS),
        "rq1_stability.csv": (stability_tables(st), SRC_FORECASTS),
        "rq1_stability_rho.csv": (stability_rho(st), SRC_FORECASTS),
    }
    OUT.mkdir(exist_ok=True)
    for name, (t, src) in tables.items():
        assert "n" in t.columns and t["n"].notna().all(), f"{name}: n column missing or empty"
        t = t.assign(source=src)
        t.to_csv(OUT / name, index=False, encoding="utf-8-sig")
        print(f"Wrote reports/{name} ({len(t)} rows)")

    ci = tables["rq1_ci.csv"][0]
    print("\nMain comparison, paired cluster bootstrap 95% CI (diff < 0 = PM more accurate):")
    print(ci.round(4).to_string(index=False))
    rb = tables["rq1_robustness.csv"][0]
    print("\nPM − baseline MAE across checks:")
    print(rb[rb.metric == "diff_MAE"].round(3).to_string(index=False))
    print("\nPM − baseline MAE by field (descriptive, 6 programs each):")
    print(tables["rq1_forest_field.csv"][0].round(3).to_string(index=False))
    print("\nSpearman correlations:")
    print(tables["rq1_stability_rho.csv"][0].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
