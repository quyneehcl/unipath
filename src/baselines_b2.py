"""Baseline B2

B2: pred = mean of the t-1 and t-2 cutoffs, each converted to year-t scale (2023-2026).

PM reference:
- pm.pick_prev(prev_rows, combo) returns (None, None) when empty, otherwise
  (the selected cutoff row, its reference combo).
- B2 uses the two historical cutoffs (t-1 and t-2), each converted to scale_t.
- forecasts_pm.csv has prev_cutoff, prev_scale, scale, cutoff, and dist_id.
  It has no scale_t or cutoff_30 columns; scale is the current year's scale,
  and actual_30 is the cutoff expressed on the 30-point scale.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
if __package__:
    from src.pm import pick_prev
else:
    from pm import pick_prev

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
DEFAULT_CUTOFFS = PROCESSED / "cutoffs_clean.csv"
DEFAULT_DIST_MAP = PROCESSED / "dist_map.csv"
DEFAULT_PM = PROCESSED / "forecasts_pm.csv"
DEFAULT_OUT = PROCESSED / "forecasts_baseline_b2.csv"
DEFAULT_MISSING = PROCESSED / "baseline_b2_missing_prev.csv"

B2_YEARS = range(2023, 2027)
METHOD = "B2"

ROWS_PER_YEAR = {2023: 37, 2024: 36, 2025: 57, 2026: 40}
MAIN_PER_YEAR = 36
EXPECTED_MAIN = 144

# Column order copied from data/processed/forecasts_pm.csv (starts with `method`).
COLS = [
    "method", "year", "program_id", "university", "program_name", "field", "combo",
    "is_main", "scale", "status", "pred", "pred_30", "actual_30", "err_30",
    "p_err", "prev_year", "prev_combo", "prev_cutoff", "prev_scale", "p_prev",
    "clamped", "flag_cert", "formula_change", "formula_change_any", "combo_offset",
    "dist_id", "prev_dist_id", "cutoff", "p_actual", "p_shift", "p_actual_clamped",
]
OUT_COLUMNS = [
    "method", "year", "program_id", "combo", "is_main",
    "pred", "pred_30", "actual_30", "err_30",
    "university", "program_name", "field", "scale", "cutoff", "dist_id",
    "prev_combo", "prev_cutoff", "prev_scale",
    "prev2_combo", "prev2_cutoff", "prev2_scale",
    "formula_change", "flag_cert", "combo_offset", "status",
]
METRICS = ["pred", "pred_30", "actual_30", "err_30"]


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
        print("WARNING: some rows have no t-1 cutoff; forecasts may be unavailable.")
    miss_df.to_csv(missing_path, index=False, encoding="utf-8-sig")
    print(f"Missing-history list saved to {missing_path}")
    print(f"k=1 get_prev matches forecasts_pm.csv ({len(pm)} rows).")
    return idx


def load(cutoffs_path=DEFAULT_CUTOFFS, dist_map_path=DEFAULT_DIST_MAP):
    cutoffs = pd.read_csv(cutoffs_path, encoding="utf-8-sig")
    dist_map = pd.read_csv(dist_map_path, encoding="utf-8-sig",
                           dtype={"dist_id": str})
    return cutoffs, dist_map


def predict_b2(prev1, prev2, scale):
    """B2: average t-1 and t-2 cutoffs after converting both to year-t scale."""
    if prev1 is None or prev2 is None:
        return np.nan

    cutoff1, scale1 = prev1
    cutoff2, scale2 = prev2
    if not all(np.isfinite(v) and v != 0
               for v in (cutoff1, scale1, cutoff2, scale2, scale)):
        return np.nan

    pred1 = cutoff1 * scale / scale1
    pred2 = cutoff2 * scale / scale2
    return round((pred1 + pred2) / 2, 2)


def run(cutoffs: pd.DataFrame, dist_map: pd.DataFrame, idx=None) -> pd.DataFrame:
    cut = cutoffs.reset_index(drop=True).copy()
    cut["combo_main"] = cut["combo_main"].astype(str).str.strip()
    dist_map = dist_map.copy()
    dist_map["combo"] = dist_map["combo"].str.strip()
    key = dist_map.set_index(["year", "program_id", "combo"])
    ids = key["dist_id"].to_dict()
    if idx is None:
        idx = build_index(cut, dist_map)

    rows = []
    for r in cut[cut["year"].isin(B2_YEARS)].itertuples(index=False):
        year = int(r.year)
        combo = r.combo_main
        scale = float(r.scale)
        is_main = int(key["is_main"].get((year, r.program_id, combo), 0))

        prev1, prev_combo1 = _get_prev_record(
            year, r.program_id, combo, is_main, 1, idx)
        prev2, prev_combo2 = _get_prev_record(
            year, r.program_id, combo, is_main, 2, idx)

        pred = predict_b2(prev1, prev2, scale)
        ok = pd.notna(pred)
        actual_30 = round(float(r.cutoff) * 30 / scale, 4)
        pred_30 = round(pred * 30 / scale, 4) if ok else np.nan
        err_30 = round(pred_30 - actual_30, 4) if ok else np.nan

        if prev1 is None or prev2 is None:
            status = "no_prev_row"
        elif prev_combo1 != combo or prev_combo2 != combo:
            status = "fallback_main_prev"
        else:
            status = "ok"

        rows.append({
            "method": METHOD, "year": year, "program_id": r.program_id,
            "combo": combo, "is_main": is_main,
            "pred": pred, "pred_30": pred_30, "actual_30": actual_30,
            "err_30": err_30,
            "university": r.university, "program_name": r.program_name,
            "field": r.field, "scale": scale, "cutoff": float(r.cutoff),
            "dist_id": ids.get((year, r.program_id, combo)),
            "prev_combo": prev_combo1,
            "prev_cutoff": prev1[0] if prev1 is not None else np.nan,
            "prev_scale": prev1[1] if prev1 is not None else np.nan,
            "prev2_combo": prev_combo2,
            "prev2_cutoff": prev2[0] if prev2 is not None else np.nan,
            "prev2_scale": prev2[1] if prev2 is not None else np.nan,
            "formula_change": int(r.formula_change),
            "flag_cert": int(r.flag_cert),
            "combo_offset": r.combo_offset,
            "status": status,
        })

    return (pd.DataFrame(rows, columns=OUT_COLUMNS)
            .sort_values(["program_id", "year", "combo"], kind="stable")
            .reset_index(drop=True))


def check(fc: pd.DataFrame, pm: pd.DataFrame) -> None:
    """Validate B2 coverage and consistency with PM's target rows."""
    if list(pm.columns) != COLS:
        raise AssertionError(
            f"Unexpected forecasts_pm.csv columns/order: {list(pm.columns)}")
    if set(fc["method"]) != {METHOD}:
        raise AssertionError(f"Unexpected methods: {set(fc['method'])}")

    counts = fc.groupby("year").size().to_dict()
    if counts != ROWS_PER_YEAR:
        raise AssertionError(f"Row counts {counts}, expected {ROWS_PER_YEAR}")
    main = fc[fc["is_main"] == 1]
    if not (main.groupby("year").size() == MAIN_PER_YEAR).all() or len(main) != EXPECTED_MAIN:
        raise AssertionError(f"Main rows {len(main)}, expected {EXPECTED_MAIN} "
                             f"({MAIN_PER_YEAR} per year)")
    if fc[METRICS].isna().any().any():
        missing = fc[METRICS].isna().sum()
        raise AssertionError(
            f"Missing forecast metrics:\\n{missing[missing > 0]}")

    keys = ["year", "program_id", "combo"]
    pm_rows = pm[pm["year"].isin(B2_YEARS)][
        keys + ["is_main", "actual_30"]
    ].drop_duplicates(keys)
    merged = fc.merge(pm_rows, on=keys, suffixes=("", "_pm"),
                      validate="one_to_one")
    if len(merged) != len(fc):
        raise AssertionError("B2 rows do not all match PM rows")
    if not (merged["is_main"] == merged["is_main_pm"]).all():
        raise AssertionError("is_main differs from forecasts_pm.csv")
    if not (merged["actual_30"].sub(merged["actual_30_pm"]).abs() < 0.0001).all():
        raise AssertionError("actual_30 differs from forecasts_pm.csv")

    expected_pred = (
        merged["prev_cutoff"] * merged["scale"] / merged["prev_scale"]
        + merged["prev2_cutoff"] * merged["scale"] / merged["prev2_scale"]
    ) / 2
    if (merged["pred"].sub(expected_pred).abs() > 0.005 + 1e-9).any():
        raise AssertionError(
            "B2 pred differs from the average of scale-adjusted t-1 and t-2 cutoffs")

    if (fc["pred"].sub(fc["pred"].round(2)).abs() > 1e-9).any():
        raise AssertionError("pred is not rounded to 2 decimals")
    if (fc["pred_30"].sub(fc["pred"] * 30 / fc["scale"]).abs() > 1e-3).any():
        raise AssertionError("pred_30 != pred * 30 / scale")
    if (fc["err_30"].sub(fc["pred_30"] - fc["actual_30"]).abs() > 1e-3).any():
        raise AssertionError("err_30 != pred_30 - actual_30 (sign?)")
    over = fc["pred_30"] > fc["actual_30"] + 1e-9
    if (fc.loc[over, "err_30"] <= 0).any():
        raise AssertionError("Sign error: pred_30 > actual_30 but err_30 <= 0")
    print("All B2 checks passed.")


def report(fc: pd.DataFrame) -> None:
    main = fc[fc["is_main"] == 1]
    err = main["err_30"]
    print(f"B2 err_30 (main rows, dự báo - thực tế): n={len(err)}, "
          f"mean={err.mean():.3f}, std={err.std():.3f}")
    big = main[err.abs() > 10]
    if len(big):
        print(
            f"WARNING: {len(big)} main rows with |err_30| > 10, check scale conversion.")
    print("MAE (30-pt, main rows) by year:")
    print(main.groupby("year")["err_30"].apply(
        lambda v: round(v.abs().mean(), 3)).to_string())
    print("Status counts:")
    print(fc.groupby("status").size().to_string())


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate B2 baseline")
    parser.add_argument("--cutoffs", type=Path, default=DEFAULT_CUTOFFS)
    parser.add_argument("--dist-map", type=Path, default=DEFAULT_DIST_MAP)
    parser.add_argument("--pm", type=Path, default=DEFAULT_PM)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--check", action="store_true",
                        help="validate output against forecasts_pm.csv")
    args = parser.parse_args(argv)

    check_inputs(args.cutoffs, args.dist_map, args.pm)
    cutoffs, dist_map = load(args.cutoffs, args.dist_map)
    pm = pd.read_csv(args.pm, encoding="utf-8-sig")
    idx = validate_previous(cutoffs, dist_map, pm)
    forecasts = run(cutoffs, dist_map, idx=idx)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    forecasts.to_csv(args.out, index=False, encoding="utf-8-sig")
    print(f"Wrote {args.out} ({len(forecasts)} rows)")
    report(forecasts)
    if args.check:
        check(forecasts, pm)


if __name__ == "__main__":
    main()
