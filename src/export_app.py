"""Step 8 – Export layer for the Streamlit app (requirements V4, section 2.2).

Reads only finished pipeline outputs (data/processed/, reports/) and writes the read-only
bundle the app uses to data/app/. Never re-runs a model or recomputes a metric.

    python src/export_app.py                # normal run: git tree must be clean
    python src/export_app.py --allow-dirty  # local dev only: metadata marks the export dirty

Outputs (data/app/):
    forecasts.parquet          3 forecast files stacked, 2023-2026, + abs_err_30, within05, flag_composite
    cutoffs.parquet            cutoffs_clean.csv, columns the app needs
    percentile_tables.parquet  only the (year, dist_id) pairs PM rows 2023-2026 use (t and t-1)
    results.csv, rq1_stability.csv, rq2_*.csv, rq3_*.csv   copied unchanged from reports/
    metadata.json              commit, exported_at, n_rows, pipeline_check
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
# The composite-2026 rule, method list, file list and the results check come from evaluate.py,
# so the app can never disagree with Step 6 (requirements 2.2: "imported from there, not rewritten").
from evaluate import (FORECAST_FILES, METHODS, N_COMPOSITE_2026, SUBSETS,  # noqa: E402
                      check as check_results)

PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
OUT = ROOT / "data" / "app"

FIRST_YEAR, LAST_YEAR = 2023, 2026
KEY = ["method", "year", "program_id", "combo"]
ROW_KEY = ["year", "program_id", "combo"]
EXPECTED_MAIN = {"B1": 144, "B2": 144, "PM": 144, "Ridge": 108, "Hybrid": 108}
WITHIN_TOL = 1e-9  # same tolerance as evaluate._metrics: |err| <= 0.5 + 1e-9

SHARED_COLS = ["method", "year", "program_id", "combo", "is_main", "pred", "pred_30", "actual_30",
               "err_30", "p_err", "clamped", "university", "program_name", "field", "scale",
               "cutoff", "dist_id", "p_actual", "p_actual_clamped", "formula_change", "flag_cert",
               "combo_offset", "status"]
PM_ONLY_COLS = ["prev_year", "prev_combo", "prev_cutoff", "prev_scale", "p_prev", "prev_dist_id",
                "p_shift", "formula_change_any"]
CUTOFF_COLS = ["year", "program_id", "university", "program_name", "field", "combo_main", "combos",
               "row_type", "cutoff", "scale", "cutoff_30", "formula", "formula_change",
               "formula_change_any", "flag_cert", "combo_offset", "source_url", "note"]
PCT_COLS = ["year", "dist_id", "score", "n_ge", "n_eq", "p_upper", "N"]
REPORT_FILES = ["results.csv", "rq2_mae_by_year.csv", "rq2_by_combo.csv", "rq2_regression.csv",
                "rq2_rows.csv", "rq2_combo_stats.csv", "rq3_summary.csv", "rq3_coef_importance.csv",
                "rq1_stability.csv"]
APP_FILES = {"forecasts.parquet", "cutoffs.parquet", "percentile_tables.parquet",
             "metadata.json", *REPORT_FILES}


# ---------------------------------------------------------------------------
# git
# ---------------------------------------------------------------------------
def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True,
                          capture_output=True, text=True).stdout


def git_state() -> tuple[str, list[str]]:
    """Return (HEAD hash, dirty paths). Changes under data/app/ are ignored: they are this
    script's own output from an earlier run."""
    commit = _git("rev-parse", "HEAD").strip()
    dirty = [line for line in _git("status", "--porcelain").splitlines()
             if not line[3:].strip('"').startswith("data/app/")]
    return commit, dirty


# ---------------------------------------------------------------------------
# builders
# ---------------------------------------------------------------------------
def _read_csv(path: Path) -> pd.DataFrame:
    assert path.exists(), f"missing input {path.relative_to(ROOT)}"
    return pd.read_csv(path, encoding="utf-8-sig")


def build_forecasts() -> pd.DataFrame:
    frames = []
    for name in FORECAST_FILES:
        f = _read_csv(PROCESSED / name)
        need = SHARED_COLS + (PM_ONLY_COLS if name == "forecasts_pm.csv" else [])
        missing = set(need) - set(f.columns)
        assert not missing, f"{name} missing columns {sorted(missing)}"
        keep = [c for c in SHARED_COLS + PM_ONLY_COLS if c in f.columns]
        frames.append(f[keep])
    fc = pd.concat(frames, ignore_index=True)
    fc = fc[fc["year"].between(FIRST_YEAR, LAST_YEAR)].copy()

    unknown = set(fc["method"]) - set(METHODS)
    assert not unknown, f"unknown methods {unknown}"
    dup = fc[fc.duplicated(KEY, keep=False)]
    assert dup.empty, f"duplicate keys {KEY}:\n{dup[KEY].to_string(index=False)}"

    # Sign convention (2.4): err_30 = pred_30 - actual_30, positive = forecast above actual.
    gap = (fc["err_30"] - (fc["pred_30"] - fc["actual_30"])).abs().max()
    assert gap < 1e-9, f"err_30 != pred_30 - actual_30 (max gap {gap})"
    main = fc["is_main"] == 1
    assert fc.loc[main, ["pred", "pred_30", "err_30"]].notna().all().all(), "NaN forecast on a main row"

    fc["abs_err_30"] = fc["err_30"].abs()
    fc["within05"] = fc["abs_err_30"] <= 0.5 + WITHIN_TOL
    keep_mask = SUBSETS["drop_composite2026"](fc)  # True = row kept in the robustness check
    fc["flag_composite"] = (~keep_mask).astype("int8")

    n_main = fc[main].groupby("method").size().to_dict()
    assert n_main == EXPECTED_MAIN, f"main rows per method {n_main}, expected {EXPECTED_MAIN}"
    n_comp = fc.loc[main & (fc["flag_composite"] == 1), ROW_KEY].drop_duplicates().shape[0]
    assert n_comp == N_COMPOSITE_2026, f"{n_comp} composite main rows, expected {N_COMPOSITE_2026}"

    for c in ["year", "is_main", "clamped", "p_actual_clamped", "formula_change", "flag_cert", "scale"]:
        fc[c] = fc[c].astype("int16")
    fc["prev_year"] = fc["prev_year"].astype("Int16")
    order = {m: i for i, m in enumerate(METHODS)}
    fc = fc.sort_values(["year", "program_id", "combo", "method"],
                        key=lambda s: s.map(order) if s.name == "method" else s, kind="stable")
    return fc.reset_index(drop=True)


def build_cutoffs(fc: pd.DataFrame) -> pd.DataFrame:
    c = _read_csv(PROCESSED / "cutoffs_clean.csv")
    missing = set(CUTOFF_COLS) - set(c.columns)
    assert not missing, f"cutoffs_clean.csv missing columns {sorted(missing)}"
    c = c[CUTOFF_COLS].copy()
    # combo_main is the row's own combination for per_combo rows; shared rows cover `combos`.
    assert not c.duplicated(["year", "program_id", "combo_main"]).any(), "duplicate cutoff rows"
    assert c["source_url"].notna().all(), "cutoff rows without source_url"

    # All methods must agree on the actual cutoff of a row before one copy is kept per row.
    n_actual = fc.groupby(ROW_KEY)["actual_30"].agg(lambda s: s.round(9).nunique())
    bad = n_actual[n_actual > 1]
    assert bad.empty, f"methods disagree on actual_30 for {len(bad)} rows, e.g. {list(bad.index[:5])}"

    # Every forecast's actual cutoff must be found in cutoffs and agree (no silent drop).
    m = fc[ROW_KEY + ["actual_30"]].drop_duplicates(ROW_KEY).merge(
        c[["year", "program_id", "combo_main", "cutoff_30"]],
        left_on=ROW_KEY, right_on=["year", "program_id", "combo_main"], how="left",
        validate="one_to_one")
    assert m["cutoff_30"].notna().all(), \
        f"{m['cutoff_30'].isna().sum()} forecast rows have no matching cutoff row"
    gap = (m["actual_30"] - m["cutoff_30"]).abs().max()
    assert gap < 1e-9, f"forecast actual_30 differs from cutoffs cutoff_30 (max gap {gap})"
    return c.sort_values(["program_id", "year", "combo_main"]).reset_index(drop=True)


def build_percentiles(fc: pd.DataFrame) -> pd.DataFrame:
    pm = fc[fc["method"] == "PM"]
    pairs = pd.concat([
        pm[["year", "dist_id"]],
        pm[["prev_year", "prev_dist_id"]].rename(columns={"prev_year": "year", "prev_dist_id": "dist_id"}),
    ]).dropna().astype({"year": "int16"}).drop_duplicates()

    pt = pd.read_parquet(PROCESSED / "percentile_tables.parquet")
    missing = set(PCT_COLS) - set(pt.columns)
    assert not missing, f"percentile_tables.parquet missing columns {sorted(missing)}"
    pt = pt[PCT_COLS].merge(pairs, on=["year", "dist_id"], how="inner")
    got = pt[["year", "dist_id"]].drop_duplicates()
    assert len(got) == len(pairs), \
        f"{len(pairs) - len(got)} (year, dist_id) pairs used by PM have no percentile table"
    return pt.sort_values(["year", "dist_id", "score"]).reset_index(drop=True)


def check_headlines(fc: pd.DataFrame, res: pd.DataFrame) -> None:
    """Cross-check only (nothing is written): MAE of the exported errors must equal results.csv,
    so the app and the report show the same evidence."""
    for ts, first, methods in [("RQ1", 2023, ["B1", "B2", "PM"]), ("RQ3", 2024, METHODS)]:
        sub = fc[(fc["is_main"] == 1) & (fc["year"] >= first) & fc["method"].isin(methods)]
        ours = sub.groupby("method")["abs_err_30"].agg(["mean", "size"])
        rep = res[(res["analysis"] == "main") & (res["test_set"] == ts) & (res["subset"] == "all")
                  & (res["year"] == "all") & (res["period"] == f"{first}-2026")
                  & (res["metric"] == "MAE") & res["ci_lo"].isna()].set_index("method")
        for m in methods:
            assert abs(ours.loc[m, "mean"] - rep.loc[m, "value"]) < 1e-5, \
                f"{ts} {m}: export MAE {ours.loc[m, 'mean']:.6f} != results.csv {rep.loc[m, 'value']}"
            assert ours.loc[m, "size"] == rep.loc[m, "n"], f"{ts} {m}: n differs from results.csv"


def check_random_rows(n: int = 10, seed: int = 2010) -> None:
    """AC1: read the written forecasts.parquet back and compare n random rows with the source
    CSVs value by value (forecast, actual, errors, flags)."""
    out = pd.read_parquet(OUT / "forecasts.parquet")
    src = pd.concat([_read_csv(PROCESSED / f) for f in FORECAST_FILES], ignore_index=True)
    cols = ["pred", "pred_30", "cutoff", "actual_30", "err_30", "p_err", "scale", "is_main",
            "clamped", "flag_cert", "formula_change", "p_actual_clamped", "status"]
    sample = out.sample(n, random_state=seed)
    m = sample[KEY + cols].merge(src[KEY + cols], on=KEY, how="left", suffixes=("", "_src"),
                                 validate="one_to_one")
    for c in cols:
        a, b = m[c], m[f"{c}_src"]
        same = (a == b) | (a.isna() & b.isna())
        if pd.api.types.is_float_dtype(b):
            same |= (a.astype(float) - b).abs() < 1e-9
        assert same.all(), f"random-row check: {c} differs from source for {m.loc[~same, KEY].values.tolist()}"
    print(f"  random-row check: {n} rows match the source files")


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Step 8 – export data/app/ for the Streamlit app")
    ap.add_argument("--allow-dirty", action="store_true",
                    help="local dev only: export from an uncommitted tree (metadata marks it dirty)")
    args = ap.parse_args(argv)

    commit, dirty = git_state()
    if dirty and not args.allow_dirty:
        sys.exit("export_app: git tree is not clean, so metadata.json would record the wrong "
                 "commit. Commit or stash first:\n  " + "\n  ".join(dirty))

    res = pd.read_csv(REPORTS / "results.csv", encoding="utf-8-sig", dtype={"year": str})
    check_results(res)  # same check as `python src/evaluate.py --check`

    fc = build_forecasts()
    cut = build_cutoffs(fc)
    pct = build_percentiles(fc)
    check_headlines(fc, res)

    OUT.mkdir(parents=True, exist_ok=True)
    n_rows = {}
    for name, df in [("forecasts.parquet", fc), ("cutoffs.parquet", cut),
                     ("percentile_tables.parquet", pct)]:
        df.to_parquet(OUT / name, index=False)
        n_rows[name] = len(df)
    for name in REPORT_FILES:
        src = REPORTS / name
        assert src.exists(), f"missing input reports/{name}"
        shutil.copyfile(src, OUT / name)
        n_rows[name] = len(pd.read_csv(src, encoding="utf-8-sig"))

    meta = {
        "commit": commit,
        "dirty": bool(dirty),
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "pipeline_check": "passed",
        "years": [FIRST_YEAR, LAST_YEAR],
        "n_rows": n_rows,
    }
    (OUT / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    # N1 / AC4: data/app/ may hold only the files listed in section 2.2.
    extra = {p.name for p in OUT.iterdir()} - APP_FILES - {".gitkeep"}
    assert not extra, f"data/app/ holds files outside section 2.2: {sorted(extra)}"
    size_mb = sum(p.stat().st_size for p in OUT.iterdir()) / 2**20
    assert size_mb < 5, f"data/app/ is {size_mb:.1f} MB, budget is 5 MB (N3)"

    print(f"export_app: wrote data/app/ ({size_mb:.2f} MB) from commit {commit[:10]}"
          + (" [DIRTY]" if dirty else ""))
    for k, v in n_rows.items():
        print(f"  {k:28s} {v:>7,} rows")
    check_random_rows()


if __name__ == "__main__":
    main()
