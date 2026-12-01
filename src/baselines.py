"""Step 5a: historical-cutoff baselines (Methodology 5.1).

B1: pred = C_{t-1} * scale_t / scale_{t-1}                         (years 2022-2026)
B2: pred = mean of C_{t-1}, C_{t-2}, each converted to scale_t      (years 2023-2026)

Both methods are written to one file, data/processed/forecasts_baseline.csv
(column `method` = "B1" / "B2"), as agreed in the table of intermediate files.

Sign conventions (decision 24/11), same as forecasts_pm.csv:
- err_30 = pred_30 - actual_30 (30-point scale)
- p_err  = p_t(pred) - p_t(C_t), both looked up in year t's percentile table
  (dist_id of the row) with the interpolation rule of pm.Dist.score_to_p.
- clamped = 1 when pred lies outside the score range of year t's table
  (p_t(pred) clamped to the end of the table); p_actual_clamped likewise for C_t.

PM reference:
- pm.pick_prev(prev_rows, combo) returns (None, None) when empty, otherwise
  (the selected cutoff row, its reference combo).
- forecasts_pm.csv has prev_cutoff, prev_scale, scale, cutoff, dist_id, p_actual.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
if __package__:
    from src.pm import pick_prev, load_tables
else:
    from pm import pick_prev, load_tables

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
DEFAULT_CUTOFFS = PROCESSED / "cutoffs_clean.csv"
DEFAULT_DIST_MAP = PROCESSED / "dist_map.csv"
DEFAULT_PM = PROCESSED / "forecasts_pm.csv"
DEFAULT_TABLES = PROCESSED / "percentile_tables.parquet"
DEFAULT_OUT = PROCESSED / "forecasts_baseline.csv"
DEFAULT_MISSING = PROCESSED / "baseline_missing_prev.csv"

METHOD_YEARS = {"B1": range(2022, 2027), "B2": range(2023, 2027)}
# Column order of data/processed/forecasts_pm.csv (starts with `method`).
COLS = [
    "method", "year", "program_id", "university", "program_name", "field", "combo",
    "is_main", "scale", "status", "pred", "pred_30", "actual_30", "err_30",
    "p_err", "prev_year", "prev_combo", "prev_cutoff", "prev_scale", "p_prev",
    "clamped", "flag_cert", "formula_change", "formula_change_any", "combo_offset",
    "dist_id", "prev_dist_id", "cutoff", "p_actual", "p_shift", "p_actual_clamped",
]
OUT_COLUMNS = [
    "method", "year", "program_id", "combo", "is_main",
    "pred", "pred_30", "actual_30", "err_30", "p_err", "clamped",
    "university", "program_name", "field", "scale", "cutoff", "dist_id",
    "prev_combo", "prev_cutoff", "prev_scale",
    "prev2_combo", "prev2_cutoff", "prev2_scale",
    "p_pred", "p_actual", "p_actual_clamped",
    "formula_change", "flag_cert", "combo_offset", "status",
]
METRICS = ["pred", "pred_30", "actual_30", "err_30", "p_err"]


def check_inputs(cutoffs_path=DEFAULT_CUTOFFS, dist_map_path=DEFAULT_DIST_MAP,
                 pm_path=DEFAULT_PM):
    """Fail explicitly when a required input is missing."""
    required = [cutoffs_path, dist_map_path, pm_path]
    missing = [Path(p) for p in required if not Path(p).is_file()]
    if missing:
        raise FileNotFoundError(
            "Missing required input file(s): " +
            ", ".join(str(p) for p in missing)
        )


def build_index(cut: pd.DataFrame, dist_map: pd.DataFrame | None = None):
    """Build direct indexes for historical combos and each program's main row."""
    cut = cut.reset_index(drop=True).copy()
    combo_column = "combo_main" if "combo_main" in cut.columns else "combo"
    if "is_main" not in cut.columns:
        if dist_map is None:
            dist_map = pd.read_csv(DEFAULT_DIST_MAP, encoding="utf-8-sig")
        main_flags = dist_map.set_index(
            ["year", "program_id", "combo"]
        )["is_main"].to_dict()
        cut["is_main"] = [
            int(main_flags.get((int(year), program_id, combo), 0))
            for year, program_id, combo in zip(
                cut["year"], cut["program_id"], cut[combo_column]
            )
        ]

    by_combo, by_main = {}, {}
    for row in cut.itertuples(index=False):
        year = int(row.year)
        program_id = row.program_id
        combo_main = str(getattr(row, combo_column)).strip()
        value = (float(row.cutoff), float(row.scale))
        listed = getattr(row, "combos", None)
        combos = (
            [c.strip() for c in str(listed).split("|") if c.strip()]
            if pd.notna(listed) else [combo_main]
        )
        if combo_main not in combos:
            combos.append(combo_main)
        for combo in combos:
            key = (year, program_id, combo)
            if key in by_combo:
                raise ValueError(f"Duplicate cutoff lookup key: {key}")
            by_combo[key] = value
        if int(row.is_main) == 1:
            key = (year, program_id)
            if key in by_main:
                raise ValueError(f"Multiple main cutoff rows for {key}")
            by_main[key] = (*value, combo_main)

    by_program_year = {
        (program_id, int(year)): group
        for (program_id, year), group in cut.groupby(
            ["program_id", "year"], sort=False
        )
    }
    return by_combo, by_main, by_program_year


def _get_prev_record(year, program_id, combo, is_main, k, idx):
    """Return ((cutoff, scale), reference_combo) of year-k, or (None, None)."""
    by_combo, by_main, by_program_year = idx
    previous_year = int(year) - k
    program_id = str(program_id)
    if int(is_main) == 1:
        value = by_main.get((previous_year, program_id))
        return (value[:2], value[2]) if value is not None else (None, None)

    if k == 2:
        # PM's selector for t-2 non-main rows, against year t-2 directly.
        rows = by_program_year.get((program_id, previous_year))
        if rows is not None:
            previous, previous_combo = pick_prev(rows, str(combo).strip())
            if previous is not None:
                value = (float(previous["cutoff"]), float(previous["scale"]))
                return value, previous_combo
        value = by_main.get((previous_year, program_id))
        return (value[:2], value[2]) if value is not None else (None, None)

    value = by_combo.get((previous_year, program_id, str(combo).strip()))
    if value is not None:
        return value, str(combo).strip()
    value = by_main.get((previous_year, program_id))
    return (value[:2], value[2]) if value is not None else (None, None)


def get_prev(year, program_id, combo, is_main, k, idx):
    """Return (cutoff, scale) from year-k, or (nan, nan) if unavailable."""
    if k not in (1, 2):
        raise ValueError(f"k must be 1 or 2, got {k!r}")
    value, _ = _get_prev_record(year, program_id, combo, is_main, k, idx)
    return value[:2] if value is not None else (np.nan, np.nan)


def validate_previous(cut, dist_map, pm, missing_path=DEFAULT_MISSING):
    """Verify k=1 against PM; log rows with no t-1 / t-2 history for the team."""
    idx = build_index(cut, dist_map)
    results = [
        get_prev(r.year, r.program_id, r.combo, r.is_main, 1, idx)
        for r in pm.itertuples(index=False)
    ]
    actual = np.asarray(results, dtype=float)
    expected = pm[["prev_cutoff", "prev_scale"]].to_numpy(dtype=float)
    bad = (~np.isclose(actual, expected, equal_nan=True)).any(axis=1)
    if bad.any():
        rows = pm.loc[bad, ["year", "program_id", "combo", "is_main",
                            "prev_combo", "prev_cutoff", "prev_scale"]].copy()
        rows["get_prev_cutoff"] = actual[bad, 0]
        rows["get_prev_scale"] = actual[bad, 1]
        print("k=1 mismatches against forecasts_pm.csv:")
        print(rows.to_string(index=False))
        raise AssertionError(
            f"get_prev differs from PM for {int(bad.sum())} rows")

    missing = []
    for r in pm.itertuples(index=False):
        for k in (1, 2):
            prev = get_prev(r.year, r.program_id, r.combo, r.is_main, k, idx)
            if np.isnan(prev[0]) or np.isnan(prev[1]):
                missing.append({"k": k, "year": int(r.year),
                                "program_id": r.program_id, "combo": r.combo,
                                "is_main": int(r.is_main)})
    miss_df = pd.DataFrame(
        missing, columns=["k", "year", "program_id", "combo", "is_main"])
    for k in (1, 2):
        sub = miss_df[miss_df["k"] == k]
        print(f"No t-{k} cutoff: {len(sub)} forecast rows, "
              f"by year: {sub.groupby('year').size().to_dict()}")
    if (miss_df["k"] == 1).any():
        print("WARNING: some rows have no t-1 cutoff; B1/B2 will be NaN there.")
    miss_df.to_csv(missing_path, index=False, encoding="utf-8-sig")
    print(f"Missing-history list saved to {missing_path}")
    print(f"k=1 get_prev matches forecasts_pm.csv ({len(pm)} rows).")
    return idx


def load(cutoffs_path=DEFAULT_CUTOFFS, dist_map_path=DEFAULT_DIST_MAP):
    cutoffs = pd.read_csv(cutoffs_path, encoding="utf-8-sig")
    dist_map = pd.read_csv(dist_map_path, encoding="utf-8-sig",
                           dtype={"dist_id": str})
    return cutoffs, dist_map


def check_tables(tables_path=DEFAULT_TABLES):
    if not Path(tables_path).is_file():
        raise FileNotFoundError(f"Missing required input file: {tables_path}")


def predict_b1(prev, scale):
    """B1: C_{t-1} * scale_t / scale_{t-1}, rounded to 2 decimals."""
    if prev is None:
        return np.nan
    return round(prev[0] * scale / prev[1], 2)


def predict_b2(prev1, prev2, scale):
    """B2: average t-1 and t-2 cutoffs after converting both to year-t scale."""
    if prev1 is None or prev2 is None:
        return np.nan
    cutoff1, scale1 = prev1
    cutoff2, scale2 = prev2
    if not all(np.isfinite(v) and v != 0
               for v in (cutoff1, scale1, cutoff2, scale2, scale)):
        return np.nan
    return round((cutoff1 * scale / scale1 + cutoff2 * scale / scale2) / 2, 2)


def run(cutoffs: pd.DataFrame, dist_map: pd.DataFrame, tables: dict,
        idx=None) -> pd.DataFrame:
    cut = cutoffs.reset_index(drop=True).copy()
    cut["combo_main"] = cut["combo_main"].astype(str).str.strip()
    dist_map = dist_map.copy()
    dist_map["combo"] = dist_map["combo"].str.strip()
    key = dist_map.set_index(["year", "program_id", "combo"])
    ids = key["dist_id"].to_dict()
    if idx is None:
        idx = build_index(cut, dist_map)

    all_years = sorted(set().union(*METHOD_YEARS.values()))
    rows = []
    for r in cut[cut["year"].isin(all_years)].itertuples(index=False):
        year = int(r.year)
        combo = r.combo_main
        scale = float(r.scale)
        cutoff = float(r.cutoff)
        is_main = int(key["is_main"].get((year, r.program_id, combo), 0))
        dist_id = ids.get((year, r.program_id, combo))
        dist = tables.get((year, dist_id)) if dist_id is not None else None
        if dist is None:
            raise KeyError(f"No percentile table for {(year, r.program_id, combo, dist_id)}")
        p_act, act_clamped = dist.score_to_p(cutoff)
        actual_30 = round(cutoff * 30 / scale, 4)

        prev1, combo1 = _get_prev_record(year, r.program_id, combo, is_main, 1, idx)
        prev2, combo2 = _get_prev_record(year, r.program_id, combo, is_main, 2, idx)

        for method, years in METHOD_YEARS.items():
            if year not in years:
                continue
            if method == "B1":
                pred = predict_b1(prev1, scale)
                used = [(prev1, combo1)]
            else:
                pred = predict_b2(prev1, prev2, scale)
                used = [(prev1, combo1), (prev2, combo2)]
            ok = pd.notna(pred)
            if any(p is None for p, _ in used):
                status = "no_prev_row"
            elif any(c != combo for _, c in used):
                status = "fallback_main_prev"
            else:
                status = "ok"

            pred_30 = round(pred * 30 / scale, 4) if ok else np.nan
            err_30 = round(pred_30 - actual_30, 4) if ok else np.nan
            if ok:
                p_pred, clamped = dist.score_to_p(float(pred))
                p_err = round(p_pred - p_act, 6)
            else:
                p_pred, clamped, p_err = np.nan, False, np.nan

            rows.append({
                "method": method, "year": year, "program_id": r.program_id,
                "combo": combo, "is_main": is_main,
                "pred": pred, "pred_30": pred_30, "actual_30": actual_30,
                "err_30": err_30, "p_err": p_err, "clamped": int(clamped),
                "university": r.university, "program_name": r.program_name,
                "field": r.field, "scale": scale, "cutoff": cutoff,
                "dist_id": dist_id,
                "prev_combo": combo1,
                "prev_cutoff": prev1[0] if prev1 is not None else np.nan,
                "prev_scale": prev1[1] if prev1 is not None else np.nan,
                "prev2_combo": combo2 if method == "B2" else np.nan,
                "prev2_cutoff": prev2[0] if method == "B2" and prev2 is not None else np.nan,
                "prev2_scale": prev2[1] if method == "B2" and prev2 is not None else np.nan,
                "p_pred": round(p_pred, 6) if ok else np.nan,
                "p_actual": round(p_act, 6),
                "p_actual_clamped": int(act_clamped),
                "formula_change": int(r.formula_change),
                "flag_cert": int(r.flag_cert),
                "combo_offset": r.combo_offset,
                "status": status,
            })

    return (pd.DataFrame(rows, columns=OUT_COLUMNS)
            .sort_values(["method", "program_id", "year", "combo"], kind="stable")
            .reset_index(drop=True))


def check(fc: pd.DataFrame, pm: pd.DataFrame) -> None:
    """Validate coverage of B1/B2 and consistency with PM."""
    if list(pm.columns) != COLS:
        raise AssertionError(
            f"Unexpected forecasts_pm.csv columns/order: {list(pm.columns)}")
    if set(fc["method"]) != set(METHOD_YEARS):
        raise AssertionError(f"Unexpected methods: {set(fc['method'])}")
    if fc[METRICS].isna().any().any():
        missing = fc[METRICS].isna().sum()
        raise AssertionError(f"Missing forecast metrics:\n{missing[missing > 0]}")

    keys = ["year", "program_id", "combo"]
    pm_rows = pm[keys + ["is_main", "actual_30", "prev_cutoff", "prev_scale",
                         "dist_id", "p_actual", "p_actual_clamped"]
                 ].drop_duplicates(keys)

    # Expected coverage comes from forecasts_pm.csv (same target rows as PM),
    # so adding or dropping PM rows does not break --check.
    for method, years in METHOD_YEARS.items():
        sub = fc[fc["method"] == method]
        pm_years = pm[pm["year"].isin(years)]
        expected = pm_years.groupby("year").size().to_dict()
        counts = sub.groupby("year").size().to_dict()
        if counts != expected:
            raise AssertionError(
                f"{method} row counts {counts}, expected {expected} (from PM)")
        exp_main = pm_years[pm_years["is_main"] == 1].groupby("year").size().to_dict()
        got_main = sub[sub["is_main"] == 1].groupby("year").size().to_dict()
        if got_main != exp_main:
            raise AssertionError(
                f"{method} main rows {got_main}, expected {exp_main} (from PM)")

        m = sub.merge(pm_rows, on=keys, suffixes=("", "_pm"), validate="one_to_one")
        if len(m) != len(sub):
            raise AssertionError(f"{method} rows do not all match PM rows")
        for col in ("is_main", "dist_id", "p_actual_clamped"):
            if not (m[col] == m[f"{col}_pm"]).all():
                raise AssertionError(f"{method}: {col} differs from forecasts_pm.csv")
        for col, tol in (("actual_30", 1e-4), ("p_actual", 1e-6)):
            if not (m[col].sub(m[f"{col}_pm"]).abs() <= tol).all():
                raise AssertionError(f"{method}: {col} differs from forecasts_pm.csv")
        if not (np.isclose(m["prev_cutoff"], m["prev_cutoff_pm"])
                & np.isclose(m["prev_scale"], m["prev_scale_pm"])).all():
            raise AssertionError(f"{method}: t-1 cutoff differs from forecasts_pm.csv")

        # pred is rounded to 2 decimals, so allow 0.005.
        b1 = m["prev_cutoff_pm"] * m["scale"] / m["prev_scale_pm"]
        expected = b1 if method == "B1" else (
            b1 + m["prev2_cutoff"] * m["scale"] / m["prev2_scale"]) / 2
        if (m["pred"].sub(expected).abs() > 0.005 + 1e-9).any():
            raise AssertionError(f"{method} pred differs from its formula")

    if (fc["pred"].sub(fc["pred"].round(2)).abs() > 1e-9).any():
        raise AssertionError("pred is not rounded to 2 decimals")
    if (fc["pred_30"].sub(fc["pred"] * 30 / fc["scale"]).abs() > 1e-3).any():
        raise AssertionError("pred_30 != pred * 30 / scale")
    if (fc["err_30"].sub(fc["pred_30"] - fc["actual_30"]).abs() > 1e-3).any():
        raise AssertionError("err_30 != pred_30 - actual_30 (sign?)")
    over = fc["pred_30"] > fc["actual_30"] + 1e-9
    if (fc.loc[over, "err_30"] <= 0).any():
        raise AssertionError("Sign error: pred_30 > actual_30 but err_30 <= 0")
    if (fc["p_err"].sub(fc["p_pred"] - fc["p_actual"]).abs() > 2e-6).any():
        raise AssertionError("p_err != p_pred - p_actual (sign?)")
    # Upper-tail percentile: a higher score has a smaller p, so p_err <= 0 when
    # pred > cutoff (equality only when both are clamped at the same end).
    up = fc["pred"] > fc["cutoff"] + 1e-9
    if (fc.loc[up, "p_err"] > 1e-9).any():
        raise AssertionError("Sign error: pred > cutoff but p_err > 0")
    print("All B1/B2 checks passed.")


def report(fc: pd.DataFrame) -> None:
    for method, sub in fc.groupby("method"):
        main = sub[sub["is_main"] == 1]
        err = main["err_30"]
        print(f"\n{method} err_30 (main rows, dự báo - thực tế): n={len(err)}, "
              f"mean={err.mean():.3f}, std={err.std():.3f}")
        big = main[err.abs() > 10]
        if len(big):
            print(f"WARNING: {len(big)} main rows with |err_30| > 10, "
                  "check scale conversion.")
        by_year = main.groupby("year").agg(
            MAE=("err_30", lambda v: round(v.abs().mean(), 3)),
            MAE_p=("p_err", lambda v: round(v.abs().mean(), 4)),
            clamped=("clamped", "sum"))
        print(f"{method} by year (main rows):")
        print(by_year.to_string())
        cl = sub[sub["clamped"] == 1]
        if len(cl):
            print(f"{method} clamped forecasts: " + ", ".join(
                f"{r.year} {r.program_id} {r.combo} (is_main={r.is_main})"
                for r in cl.itertuples()))
        print(f"{method} status counts: {sub.groupby('status').size().to_dict()}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate B1 and B2 baselines")
    parser.add_argument("--cutoffs", type=Path, default=DEFAULT_CUTOFFS)
    parser.add_argument("--dist-map", type=Path, default=DEFAULT_DIST_MAP)
    parser.add_argument("--pm", type=Path, default=DEFAULT_PM)
    parser.add_argument("--tables", type=Path, default=DEFAULT_TABLES)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--missing", type=Path, default=DEFAULT_MISSING)
    parser.add_argument("--check", action="store_true",
                        help="validate output against forecasts_pm.csv")
    args = parser.parse_args(argv)

    check_inputs(args.cutoffs, args.dist_map, args.pm)
    check_tables(args.tables)
    cutoffs, dist_map = load(args.cutoffs, args.dist_map)
    pm = pd.read_csv(args.pm, encoding="utf-8-sig")
    tables = load_tables(args.tables)
    idx = validate_previous(cutoffs, dist_map, pm, missing_path=args.missing)
    forecasts = run(cutoffs, dist_map, tables, idx=idx)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    forecasts.to_csv(args.out, index=False, encoding="utf-8-sig")
    print(f"Wrote {args.out} ({len(forecasts)} rows: "
          f"{forecasts.groupby('method').size().to_dict()})")
    report(forecasts)
    if args.check:
        check(forecasts, pm)


if __name__ == "__main__":
    main()
