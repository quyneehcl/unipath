"""Step 6 – Evaluation: backtesting and robustness (Methodology 6, 7.1, 7.3).

Owners: Hoàng Ngọc (load_scored, summarize, bootstrap, check, main)
        Thảo Linh  (SUBSETS / robustness, by_field, make_figures, README section)

Usage:
    python src/evaluate.py                  # writes reports/results.csv (+ figures once Linh's part is in)
    python src/evaluate.py --n-boot 200     # quick run while developing
    python src/evaluate.py --check          # validate an existing reports/results.csv

Inputs : data/processed/forecasts_pm.csv, forecasts_baseline.csv, forecasts_ml.csv
Output : reports/results.csv (long format, one row per analysis × subset × period × year × field
         × method × metric), reports/figures/

Rules (docs/methodology.md "Rules for the next steps", Methodology 5.5 / 6):
  - Main rows only (is_main == 1). Test rows come from forecasts_pm.csv and every method is
    joined to them, so all methods are scored on exactly the same rows.
  - Test sets: RQ1 = 2023–2026 (B1, B2, PM; n = 144), RQ3 = 2024–2026 (all 5 methods; n = 108).
  - MAE and Within ±0.5 use every row. MAE_p leaves out p_actual_clamped == 1 (decided 1/12).
  - err_30 = pred_30 - actual_30, so bias > 0 means the method forecasts too high.
  - Bootstrap: paired cluster bootstrap by program_id, the same resamples for every method.
    A difference "A - B" < 0 means A has the lower MAE; `significant` = CI excludes 0.
  - Sensitivity (added 17/12, review): the same bootstrap with universities as clusters
    (12 clusters, 3 programs each), analysis = "sensitivity", subset = "cluster_university".
    Point estimates equal the main rows; only the CIs change.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
DEFAULT_OUT = REPORTS / "results.csv"
FORECAST_FILES = ["forecasts_pm.csv", "forecasts_baseline.csv", "forecasts_ml.csv"]

KEYS = ["year", "program_id", "combo"]
METHODS = ["B1", "B2", "PM", "Ridge", "Hybrid"]  # display order

# name: (first year, last year, methods, pairs "A - B" to test)
TEST_SETS = {
    "RQ1": (2023, 2026, ["B1", "B2", "PM"],
            [("PM", "B1"), ("PM", "B2")]),
    "RQ3": (2024, 2026, METHODS,
            [("PM", "B1"), ("PM", "B2"), ("Hybrid", "PM"), ("Ridge", "PM"), ("Ridge", "Hybrid")]),
}
# descriptive split inside each test set (guide step 7)
PERIOD_SPLITS = [(2023, 2024), (2025, 2026)]

RESULT_COLUMNS = ["analysis", "test_set", "subset", "period", "year", "field", "method",
                  "metric", "value", "ci_lo", "ci_hi", "significant", "n"]
METRICS = ["MAE", "within05", "MAE_p", "bias"]

N_BOOT = 2000
SEED = 2010


# ---------------------------------------------------------------------------
# Hoàng Ngọc
# ---------------------------------------------------------------------------
def load_forecasts(processed: Path = PROCESSED) -> pd.DataFrame:
    """Stack the three forecast files (only the shared columns + what evaluation needs)."""
    cols = KEYS + ["method", "is_main", "pred_30", "actual_30", "err_30", "p_err"]
    frames = []
    for name in FORECAST_FILES:
        f = pd.read_csv(processed / name, encoding="utf-8-sig")
        missing = set(cols) - set(f.columns)
        assert not missing, f"{name} missing columns {missing}"
        frames.append(f[cols])
    fc = pd.concat(frames, ignore_index=True)
    unknown = set(fc["method"]) - set(METHODS)
    assert not unknown, f"unknown methods {unknown}"
    return fc


def test_rows(first: int, last: int, processed: Path = PROCESSED) -> pd.DataFrame:
    """Main test rows of first..last from forecasts_pm.csv, with the metadata used for subsets."""
    pm = pd.read_csv(processed / "forecasts_pm.csv", encoding="utf-8-sig")
    meta = ["university", "program_name", "field", "flag_cert", "formula_change",
            "p_actual_clamped"]
    t = pm.loc[(pm["is_main"] == 1) & pm["year"].between(first, last), KEYS + meta]
    assert not t.duplicated(KEYS).any(), "duplicate test rows in forecasts_pm.csv"
    return t.reset_index(drop=True)


def load_scored(test_set: str, fc: pd.DataFrame | None = None,
                processed: Path = PROCESSED) -> pd.DataFrame:
    """One row per (test row, method) for the methods of `test_set`; asserts equal coverage."""
    first, last, methods, _ = TEST_SETS[test_set]
    fc = load_forecasts(processed) if fc is None else fc
    t = test_rows(first, last, processed)
    sub = fc[fc["method"].isin(methods)].drop(columns="is_main")
    # Exactly one forecast per method for every test key: a missing key plus a duplicated one
    # would keep the row count right, so check keys, not totals.
    sub = sub.merge(t[KEYS], on=KEYS, how="inner")
    dup = sub[sub.duplicated(["method"] + KEYS, keep=False)]
    assert dup.empty, (f"{test_set}: duplicate forecasts for (method, year, program_id, combo):\n"
                       f"{dup[['method'] + KEYS].drop_duplicates().to_string(index=False)}")
    test_keys = pd.MultiIndex.from_frame(t[KEYS])
    for m in methods:
        have = pd.MultiIndex.from_frame(sub.loc[sub["method"] == m, KEYS])
        missing = test_keys.difference(have)
        assert missing.empty, (f"{test_set}: {m} has no forecast for {len(missing)} test rows, "
                               f"e.g. {list(missing[:5])}")
    s = t.merge(sub, on=KEYS, how="left", validate="one_to_many")
    assert len(s) == len(t) * len(methods), f"{test_set}: {len(s)} rows, expected {len(t) * len(methods)}"
    assert s[["err_30", "p_err"]].notna().all().all(), f"{test_set}: NaN errors"
    s["method"] = pd.Categorical(s["method"], categories=methods, ordered=True)
    return s.sort_values(["method"] + KEYS, kind="stable").reset_index(drop=True)


def _metrics(g: pd.DataFrame) -> dict:
    ae = g["err_30"].abs()
    pe = g.loc[g["p_actual_clamped"] == 0, "p_err"].abs()
    return {"MAE": (ae.mean(), len(ae)),
            "within05": ((ae <= 0.5 + 1e-9).mean(), len(ae)),
            "MAE_p": (pe.mean(), len(pe)),
            "bias": (g["err_30"].mean(), len(ae))}


def summarize(scored: pd.DataFrame, test_set: str, analysis: str = "main",
              subset: str = "all", field: str = "all") -> pd.DataFrame:
    """Point metrics per method: whole test set, each test year, each period split.
    Returns rows in RESULT_COLUMNS (ci_lo / ci_hi / significant empty)."""
    first, last, _, _ = TEST_SETS[test_set]
    groups = [(f"{first}-{last}", "all", scored)]
    groups += [(f"{first}-{last}", str(y), g) for y, g in scored.groupby("year")]
    for a, b in PERIOD_SPLITS:
        lo, hi = max(a, first), min(b, last)
        if lo <= hi and (lo, hi) != (first, last):
            groups.append((f"{lo}-{hi}", "all", scored[scored["year"].between(lo, hi)]))

    rows = []
    for period, year, g in groups:
        for method, gm in g.groupby("method", observed=True):
            for metric, (value, n) in _metrics(gm).items():
                rows.append({"analysis": analysis, "test_set": test_set, "subset": subset,
                             "period": period, "year": year, "field": field,
                             "method": str(method), "metric": metric,
                             "value": value, "n": n})
    return pd.DataFrame(rows).reindex(columns=RESULT_COLUMNS)


def bootstrap(scored: pd.DataFrame, test_set: str, n_boot: int = N_BOOT, seed: int = SEED,
              analysis: str = "main", subset: str = "all", level: float = 0.95,
              cluster: str = "program_id") -> pd.DataFrame:
    """Paired cluster bootstrap by program_id (Methodology 6.4); cluster="university" resamples
    whole universities instead (sensitivity check, 17/12).

    Each resample draws len(clusters) clusters with replacement and keeps all their rows; the same
    draw is used for every method. Returns CI rows for each method's MAE (metric "MAE") and for
    each pair in TEST_SETS (metric "diff_MAE", method "A - B", value = point estimate)."""
    first, last, methods, pairs = TEST_SETS[test_set]
    ae = (scored.assign(ae=scored["err_30"].abs())
          .pivot(index=KEYS, columns="method", values="ae")[methods])  # pivot fails on duplicates
    assert ae.notna().all().all(), f"{test_set}: missing forecasts in bootstrap matrix"
    if cluster == "program_id":
        prog = ae.index.get_level_values("program_id")
    else:
        prog = (scored.drop_duplicates(KEYS).set_index(KEYS)[cluster]
                .reindex(ae.index).to_numpy())
        assert pd.notna(prog).all(), f"{test_set}: missing {cluster} for some test rows"
    codes, programs = pd.factorize(prog)
    C = len(programs)
    sums = np.zeros((C, len(methods)))
    np.add.at(sums, codes, ae.to_numpy())
    counts = np.bincount(codes, minlength=C).astype(float)

    rng = np.random.default_rng(seed)
    w = np.stack([np.bincount(rng.integers(0, C, C), minlength=C) for _ in range(n_boot)])
    mae_b = (w @ sums) / (w @ counts)[:, None]           # n_boot × methods
    point = sums.sum(0) / counts.sum()

    a = (1 - level) / 2
    period = f"{first}-{last}"
    base = {"analysis": analysis, "test_set": test_set, "subset": subset, "period": period,
            "year": "all", "field": "all", "n": int(counts.sum() / 1)}
    rows = []
    idx = {m: i for i, m in enumerate(methods)}
    for m in methods:
        lo, hi = np.quantile(mae_b[:, idx[m]], [a, 1 - a])
        rows.append({**base, "method": m, "metric": "MAE", "value": point[idx[m]],
                     "ci_lo": lo, "ci_hi": hi})
    for x, y in pairs:
        d = mae_b[:, idx[x]] - mae_b[:, idx[y]]
        lo, hi = np.quantile(d, [a, 1 - a])
        rows.append({**base, "method": f"{x} - {y}", "metric": "diff_MAE",
                     "value": point[idx[x]] - point[idx[y]], "ci_lo": lo, "ci_hi": hi,
                     "significant": int(hi < 0 or lo > 0)})
    out = pd.DataFrame(rows).reindex(columns=RESULT_COLUMNS)
    out.attrs["n_clusters"] = C
    return out


N_COMPOSITE_2026 = 6  # HCMUS ×3 + SPKT ×3 main rows in 2026 (docs/methodology.md rule 3)


def _check_block(m: pd.DataFrame, label: str, methods: list, pairs: list, with_ci: bool,
                 n_rows: int | None = None, n_p: int | None = None) -> int:
    """One block of results (one analysis × subset × test set × field, whole test period).
    Exactly one point row per method × metric, one n for all methods; with_ci: one MAE CI row per
    method and exactly `pairs` diff_MAE rows, consistent with the point MAE; else no CI rows.
    n_rows / n_p: expected n (MAE_p n defaults to n_rows - 2 .. n_rows). Returns n_rows."""
    pts = m[~m["_ci"]]
    assert len(pts), f"{label}: no rows"
    cnt = pts.groupby(["method", "metric"]).size()
    want = pd.MultiIndex.from_product([methods, METRICS], names=["method", "metric"])
    assert cnt.index.isin(want).all(), f"{label}: unexpected point rows {list(cnt.index.difference(want))}"
    assert cnt.reindex(want).eq(1).all(), \
        f"{label}: need one point row per method × metric, got\n{cnt.reindex(want).to_string()}"
    n_main = pts.loc[pts["metric"] != "MAE_p", "n"].astype(int)
    assert n_main.nunique() == 1, f"{label}: methods/metrics have different n {sorted(n_main.unique())}"
    n = int(n_main.iloc[0])
    if n_rows is not None:
        assert n == n_rows, f"{label}: n = {n}, expected {n_rows}"
    n_pp = pts.loc[pts["metric"] == "MAE_p", "n"].astype(int)
    if n_p is not None:
        assert (n_pp == n_p).all(), f"{label}: MAE_p n {sorted(n_pp.unique())}, expected {n_p}"
    else:
        assert n_pp.between(n - 2, n).all(), f"{label}: MAE_p n {sorted(n_pp.unique())} vs n = {n}"

    cis = m[m["_ci"]]
    if not with_ci:
        assert cis.empty, f"{label}: has {len(cis)} CI rows, expected none (descriptive)"
        return n
    mae_ci = cis[cis["metric"] == "MAE"]
    c = mae_ci["method"].value_counts()
    assert sorted(c.index) == sorted(methods) and (c == 1).all(), \
        f"{label}: need one MAE CI row per method, got {c.to_dict()}"
    assert (mae_ci["n"].astype(int) == n).all(), f"{label}: wrong n on MAE CI rows"
    pt_mae = pts[pts["metric"] == "MAE"].set_index("method")["value"]
    assert np.allclose(mae_ci.set_index("method")["value"].reindex(methods),
                       pt_mae.reindex(methods), atol=1e-6), f"{label}: MAE CI rows disagree with point MAE"
    d = cis[cis["metric"] == "diff_MAE"]
    assert not d.duplicated("method").any(), f"{label}: duplicate diff_MAE rows"
    assert (d["n"].astype(int) == n).all(), f"{label}: wrong n on diff_MAE rows"
    want_pairs = [f"{x} - {y}" for x, y in pairs]
    assert sorted(d["method"]) == sorted(want_pairs), \
        f"{label}: diff_MAE pairs {sorted(d['method'])}, expected {sorted(want_pairs)}"
    for x, y in pairs:
        v = d.loc[d["method"] == f"{x} - {y}", "value"].iloc[0]
        assert abs(v - (pt_mae[x] - pt_mae[y])) < 1e-5, f"{label}: {x} - {y} != MAE difference"
    assert set(cis["metric"]) <= {"MAE", "diff_MAE"}, f"{label}: unexpected CI metrics"
    return n


def _check_breakdown(full: pd.DataFrame, label: str, methods: list, first: int, last: int,
                     n: int) -> None:
    """Per-year and period-split rows of one block (all rows of the block, any year / period).
    Each year present: one point row per method × metric, one n, no CI rows; years lie in
    first..last and their n add up to the block's n. Each period split inside the test set has
    rows iff its years have rows, with n = the sum over those years. No other periods."""
    whole = f"{first}-{last}"
    yr = full[(full["year"] != "all")]
    assert (yr["period"] == whole).all(), f"{label}: year rows with period != {whole}"
    assert not yr["_ci"].any(), f"{label}: CI rows on per-year results"
    years = yr["year"].astype(int)
    assert years.between(first, last).all(), f"{label}: years outside {whole}"
    want = pd.MultiIndex.from_product([methods, METRICS], names=["method", "metric"])
    n_year = {}
    for y, g in yr.groupby(years):
        cnt = g.groupby(["method", "metric"]).size()
        assert cnt.index.isin(want).all() and cnt.reindex(want).eq(1).all(), \
            f"{label} {y}: need one row per method × metric"
        nn = g.loc[g["metric"] != "MAE_p", "n"].astype(int)
        assert nn.nunique() == 1, f"{label} {y}: different n across methods/metrics"
        n_year[int(y)] = int(nn.iloc[0])
        assert g.loc[g["metric"] == "MAE_p", "n"].astype(int).between(n_year[y] - 2, n_year[y]).all(), \
            f"{label} {y}: MAE_p n out of range"
    assert sum(n_year.values()) == n, \
        f"{label}: per-year n add up to {sum(n_year.values())}, expected {n} (years {sorted(n_year)})"

    agg = full[full["year"] == "all"]
    periods = {whole}
    for a, b in PERIOD_SPLITS:
        lo, hi = max(a, first), min(b, last)
        if lo > hi or (lo, hi) == (first, last):
            continue
        per = f"{lo}-{hi}"
        periods.add(per)
        g = agg[agg["period"] == per]
        exp = sum(v for y, v in n_year.items() if lo <= y <= hi)
        if exp == 0:
            assert g.empty, f"{label} {per}: rows but no test rows in those years"
            continue
        assert not g["_ci"].any(), f"{label} {per}: CI rows on period split"
        cnt = g.groupby(["method", "metric"]).size()
        assert cnt.index.isin(want).all() and cnt.reindex(want).eq(1).all(), \
            f"{label} {per}: need one row per method × metric"
        nn = g.loc[g["metric"] != "MAE_p", "n"].astype(int)
        assert (nn == exp).all(), f"{label} {per}: n {sorted(nn.unique())}, expected {exp}"
    assert set(agg["period"]) <= periods, f"{label}: unexpected periods {set(agg['period']) - periods}"


def check(res: pd.DataFrame) -> None:
    """Validate a full results.csv: valid CIs everywhere, and for each test set every block of
    results is present and complete (main, robustness, descriptive, sensitivity, by_field), with
    n consistent across blocks (subsets add up to the main test set)."""
    assert list(res.columns) == RESULT_COLUMNS, f"columns {list(res.columns)}"
    assert res["value"].notna().all(), "NaN in value"
    res = res.reset_index(drop=True).assign(year=res["year"].astype(str).to_numpy())
    res["_ci"] = res["ci_lo"].notna() | res["ci_hi"].notna()
    ci = res[res["_ci"]]
    assert ci[["ci_lo", "ci_hi"]].notna().all().all(), "CI row with only one bound"
    assert np.isfinite(ci[["ci_lo", "ci_hi"]].to_numpy(float)).all(), "non-finite CI bound"
    assert (ci["ci_lo"] <= ci["ci_hi"]).all(), "ci_lo > ci_hi"
    d_all = res[res["metric"] == "diff_MAE"]
    assert d_all["significant"].isin([0, 1]).all(), "significant must be 0/1 on diff_MAE rows"
    sig = ((d_all["ci_hi"] < 0) | (d_all["ci_lo"] > 0)).astype(int)
    assert (sig == d_all["significant"].astype(int)).all(), "significant does not match the CI"

    known = {"main": {"all"}, "robustness": set(SUBSETS), "descriptive": set(DESCRIPTIVE),
             "sensitivity": {"keep_ct2006", "cluster_university"}, "by_field": {"all"}}
    got = set(zip(res["analysis"], res["subset"]))
    extra = got - {(a, s) for a, subs in known.items() for s in subs}
    assert not extra, f"unexpected (analysis, subset) blocks {sorted(extra)}"

    for ts, (first, last, methods, pairs) in TEST_SETS.items():
        rts = res[res["test_set"] == ts]
        whole = rts[(rts["year"] == "all") & (rts["period"] == f"{first}-{last}")]

        def block(analysis, subset, field="all"):
            """Whole-period rows of one block; also checks its per-year / period-split rows."""
            full = rts[(rts["analysis"] == analysis) & (rts["subset"] == subset)
                       & (rts["field"] == field)]
            ms = ["PM"] if subset == "keep_ct2006" else methods
            b = full[(full["year"] == "all") & (full["period"] == f"{first}-{last}")]
            pending.append((full, f"{ts} {analysis}/{subset}/{field}", ms, b))
            return b

        pending = []

        n_main = 144 if ts == "RQ1" else 108
        # MAE_p leaves out the 2 p_actual_clamped rows (HCMUE, HNUE 2026)
        _check_block(block("main", "all"), f"{ts} main", methods, pairs, True, n_main, n_main - 2)

        n_sub = {s: _check_block(block("robustness", s), f"{ts} robustness/{s}", methods, pairs, True)
                 for s in SUBSETS}
        n_desc = {s: _check_block(block("descriptive", s), f"{ts} descriptive/{s}", methods, [], False)
                  for s in DESCRIPTIVE}
        _check_block(block("sensitivity", "keep_ct2006"), f"{ts} sensitivity/keep_ct2006",
                     ["PM"], [], False, n_main, n_main - 2)
        _check_block(block("sensitivity", "cluster_university"),
                     f"{ts} sensitivity/cluster_university", methods, pairs, True, n_main, n_main - 2)

        assert n_sub["drop_flag_cert2"] + n_desc["flag_cert2"] == n_main, \
            f"{ts}: drop_flag_cert2 + flag_cert2 rows != {n_main}"
        assert sum(n_desc[f"flag_cert{k}"] for k in (0, 1, 2)) == n_main, \
            f"{ts}: flag_cert 0/1/2 rows do not add up to {n_main}"
        assert n_sub["drop_composite2026"] == n_main - N_COMPOSITE_2026, \
            f"{ts}: drop_composite2026 n = {n_sub['drop_composite2026']}, expected {n_main - N_COMPOSITE_2026}"

        fields = sorted(set(whole.loc[whole["analysis"] == "by_field", "field"]) - {"all"})
        assert fields, f"{ts}: no by_field rows"
        n_fields = sum(_check_block(block("by_field", "all", f), f"{ts} by_field/{f}", methods, [], False)
                       for f in fields)
        assert n_fields == n_main, f"{ts}: by_field rows add up to {n_fields}, expected {n_main}"
        for full, label, ms, b in pending:
            n_b = int(b.loc[(b["metric"] == "MAE") & ~b["_ci"], "n"].iloc[0])
            _check_breakdown(full, label, ms, first, last, n_b)
    print("check: all evaluation checks passed")


# ---------------------------------------------------------------------------
# Thảo Linh
# ---------------------------------------------------------------------------
# Robustness subsets (Methodology 6.6, docs/methodology.md rule 3). Each entry: name -> function that takes a
# scored frame and returns a boolean mask of rows to KEEP. Every subset is run through summarize()
# and bootstrap() exactly like the main analysis (analysis = "robustness", subset = name).
#   - "drop_flag_cert2":   flag_cert != 2
#   - "drop_composite2026": not (year == 2026 and university is HCMUS or SPKT)  (6 rows)
# Descriptive only (summarize, no bootstrap; analysis = "descriptive"):
#   - flag_cert == 0 / 1 / 2; formula_change == 1 (ULIS 2025 ×3, OU 2026 ×2)
# Sensitivity: PM from forecasts_pm_keep_ct2006.csv vs main PM (analysis = "sensitivity").
SUBSETS = {
    "drop_flag_cert2": lambda scored: scored["flag_cert"] != 2,
    "drop_composite2026": lambda scored: ~(
        scored["year"].eq(2026) & scored["program_id"].str.startswith(("HCMUS_", "SPKT_"))
    ),
}
DESCRIPTIVE = {
    "flag_cert0": lambda scored: scored["flag_cert"] == 0,
    "flag_cert1": lambda scored: scored["flag_cert"] == 1,
    "flag_cert2": lambda scored: scored["flag_cert"] == 2,
    "formula_change1": lambda scored: scored["formula_change"] == 1,
}


def run_subsets(fc: pd.DataFrame, n_boot: int, seed: int,
                processed: Path = PROCESSED) -> pd.DataFrame:
    """Run robustness, descriptive, and ct2006 sensitivity analyses on both test sets."""
    parts = []
    for test_set in TEST_SETS:
        scored = load_scored(test_set, fc, processed)
        for name, mask_fn in SUBSETS.items():
            subset = scored.loc[mask_fn(scored)].copy()
            parts.append(summarize(subset, test_set, analysis="robustness", subset=name))
            parts.append(bootstrap(subset, test_set, n_boot, seed,
                                   analysis="robustness", subset=name))
        for name, mask_fn in DESCRIPTIVE.items():
            subset = scored.loc[mask_fn(scored)].copy()
            parts.append(summarize(subset, test_set, analysis="descriptive", subset=name))

    alt_path = processed / "forecasts_pm_keep_ct2006.csv"
    alt_pm = pd.read_csv(alt_path, encoding="utf-8-sig")
    missing = set(fc.columns) - set(alt_pm.columns)
    assert not missing, f"{alt_path.name} missing columns {missing}"
    sensitivity_fc = pd.concat(
        [fc.loc[fc["method"] != "PM"], alt_pm[fc.columns]], ignore_index=True
    )
    for test_set in TEST_SETS:
        scored = load_scored(test_set, sensitivity_fc, processed)
        pm_only = scored.loc[scored["method"] == "PM"]
        parts.append(summarize(pm_only, test_set, analysis="sensitivity",
                               subset="keep_ct2006"))

    # Sensitivity (17/12): universities as bootstrap clusters instead of programs
    for test_set in TEST_SETS:
        scored = load_scored(test_set, fc, processed)
        boot = bootstrap(scored, test_set, n_boot, seed, analysis="sensitivity",
                         subset="cluster_university", cluster="university")
        assert boot.attrs["n_clusters"] == 12, f"{test_set}: {boot.attrs['n_clusters']} universities"
        parts.append(summarize(scored, test_set, analysis="sensitivity", subset="cluster_university"))
        parts.append(boot)
    return pd.concat(parts, ignore_index=True).reindex(columns=RESULT_COLUMNS)


def by_field(fc: pd.DataFrame, processed: Path = PROCESSED) -> pd.DataFrame:
    """Summarize each field separately for both test sets; field subsets are descriptive only."""
    parts = []
    for test_set in TEST_SETS:
        scored = load_scored(test_set, fc, processed)
        for field in sorted(scored["field"].dropna().unique()):
            field_rows = scored.loc[scored["field"] == field]
            parts.append(summarize(field_rows, test_set, analysis="by_field",
                                   subset="all", field=field))
    return pd.concat(parts, ignore_index=True).reindex(columns=RESULT_COLUMNS)


def make_figures(res: pd.DataFrame, fc: pd.DataFrame, out_dir: Path = FIGURES,
                 processed: Path = PROCESSED) -> None:
    """Save yearly MAE, diff-MAE CIs, error distributions, and field MAE plots."""
    import matplotlib.pyplot as plt

    out_dir.mkdir(parents=True, exist_ok=True)

    yearly = res.loc[
        (res["analysis"] == "main") & (res["subset"] == "all")
        & (res["metric"] == "MAE") & (res["year"] != "all")
        & (res["field"] == "all")
    ]
    fig, ax = plt.subplots(figsize=(8, 5))
    for method in METHODS:
        test_set = "RQ1" if method in ("B1", "B2", "PM") else "RQ3"
        points = yearly.loc[
            (yearly["test_set"] == test_set) & (yearly["method"] == method)
        ].sort_values("year")
        if not points.empty:
            ax.plot(points["year"], points["value"], marker="o", label=method)
    ax.set(title="MAE by test year", xlabel="Test year", ylabel="MAE (30-point scale)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_dir / "mae_by_year.png", dpi=150)
    plt.close(fig)

    forest = res.loc[
        (res["analysis"] == "main") & (res["subset"] == "all")
        & (res["metric"] == "diff_MAE") & (res["year"] == "all")
        & (res["field"] == "all")
    ].copy()
    forest = forest.sort_values(["test_set", "method"]).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(9, max(4, 0.45 * len(forest))))
    y = np.arange(len(forest))
    ax.errorbar(
        forest["value"], y,
        xerr=[forest["value"] - forest["ci_lo"], forest["ci_hi"] - forest["value"]],
        fmt="o", capsize=3,
    )
    ax.axvline(0, color="black", linewidth=1, linestyle="--")
    ax.set_yticks(y, [f"{r.test_set}: {r.method}" for r in forest.itertuples()])
    ax.set(title="Paired bootstrap CI for difference in MAE",
           xlabel="Difference in MAE (first method − second method)")
    fig.tight_layout()
    fig.savefig(out_dir / "forest_diff_mae.png", dpi=150)
    plt.close(fig)

    scored = load_scored("RQ3", fc, processed)
    fig, ax = plt.subplots(figsize=(8, 5))
    methods = [str(m) for m in scored["method"].cat.categories]
    errors = [scored.loc[scored["method"] == method, "err_30"].to_numpy()
              for method in methods]
    ax.boxplot(errors, tick_labels=methods)
    ax.axhline(0, color="black", linewidth=1, linestyle="--")
    ax.set(title="Forecast errors by method (RQ3)", ylabel="err_30 (predicted − actual)")
    fig.tight_layout()
    fig.savefig(out_dir / "err_30_by_method.png", dpi=150)
    plt.close(fig)

    by_field_rows = res.loc[
        (res["analysis"] == "by_field") & (res["subset"] == "all")
        & (res["test_set"] == "RQ3") & (res["metric"] == "MAE")
        & (res["year"] == "all") & (res["period"] == "2024-2026")
    ]
    field_mae = by_field_rows.pivot(index="field", columns="method", values="value")
    fig, ax = plt.subplots(figsize=(10, 5))
    field_mae.reindex(columns=METHODS).plot(kind="bar", ax=ax)
    ax.set(title="MAE by field (RQ3)", xlabel="Field", ylabel="MAE (30-point scale)")
    ax.legend(title="Method")
    fig.tight_layout()
    fig.savefig(out_dir / "mae_by_field.png", dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Main (Hoàng Ngọc)
# ---------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description="Step 6 – Evaluation")
    ap.add_argument("--processed", type=Path, default=PROCESSED)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--n-boot", type=int, default=N_BOOT)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--no-figures", action="store_true")
    ap.add_argument("--check", action="store_true", help="only validate an existing --out file")
    args = ap.parse_args(argv)

    if args.check:
        check(pd.read_csv(args.out, encoding="utf-8-sig", dtype={"year": str}))
        return

    fc = load_forecasts(args.processed)
    parts = []
    for ts in TEST_SETS:
        scored = load_scored(ts, fc, args.processed)
        boot = bootstrap(scored, ts, args.n_boot, args.seed)
        print(f"{ts}: {scored.groupby('method', observed=True).size().iloc[0]} rows per method, "
              f"{boot.attrs['n_clusters']} programs (clusters)")
        parts += [summarize(scored, ts), boot]
    parts += [run_subsets(fc, args.n_boot, args.seed, args.processed),
              by_field(fc, args.processed)]

    res = pd.concat([p for p in parts if len(p)], ignore_index=True)
    res["year"] = res["year"].astype(str)
    for c in ("value", "ci_lo", "ci_hi"):
        res[c] = res[c].astype(float).round(6)
    check(res)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    res.to_csv(args.out, index=False, encoding="utf-8-sig")
    print(f"wrote {args.out} ({len(res)} rows)")
    if not args.no_figures:
        make_figures(res, fc, processed=args.processed)

    # console summary
    for ts in TEST_SETS:
        first, last, methods, _ = TEST_SETS[ts]
        m = res[(res.analysis == "main") & (res.test_set == ts) & (res.year == "all")
                & (res.period == f"{first}-{last}")]
        pts = m[m.ci_lo.isna()].pivot_table(index="method", columns="metric", values="value")
        pts = pts.reindex(methods)[METRICS]
        print(f"\n{ts} ({first}-{last}), main rows:")
        print(pts.round(3).to_string())
        d = m[m.metric == "diff_MAE"][["method", "value", "ci_lo", "ci_hi", "significant"]]
        print(f"paired cluster bootstrap ({args.n_boot} resamples), MAE difference A - B:")
        print(d.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
