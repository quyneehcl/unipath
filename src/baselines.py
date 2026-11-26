"""Baseline cutoff forecasts (LAST_YEAR and AVG2)."""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

if __package__:
    from src.pm import pick_prev, score_to_p
else:
    from pm import pick_prev, score_to_p

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
DEFAULT_CUTOFFS = PROCESSED / "cutoffs_clean.csv"
DEFAULT_DIST_MAP = PROCESSED / "dist_map.csv"
DEFAULT_TABLES = PROCESSED / "percentile_tables.parquet"
DEFAULT_PM = PROCESSED / "forecasts_pm.csv"
DEFAULT_OUT = PROCESSED / "forecasts_baseline.csv"
FORECAST_YEARS = range(2022, 2027)
METHODS = ("LAST_YEAR", "AVG2")
COMMON = [
    "method", "year", "program_id", "combo", "is_main",
    "pred", "pred_30", "actual_30", "err_30", "p_err",
]
EXTRA = [
    "university", "program_name", "field", "scale", "cutoff", "dist_id",
    "prev_combo", "prev_cutoff", "prev_scale",
    "prev2_combo", "prev2_cutoff", "prev2_scale", "formula_change",
    "flag_cert", "combo_offset", "status",
]
OUT_COLUMNS = COMMON + EXTRA
METRICS = ["pred", "pred_30", "actual_30", "err_30", "p_err"]


def load(cutoffs_path=DEFAULT_CUTOFFS, dist_map_path=DEFAULT_DIST_MAP,
         tables_path=DEFAULT_TABLES):
    cutoffs = pd.read_csv(cutoffs_path, encoding="utf-8-sig")
    dist_map = pd.read_csv(dist_map_path, encoding="utf-8-sig",
                           dtype={"dist_id": str})
    tables = (pd.read_parquet(tables_path) if Path(tables_path).suffix == ".parquet"
              else pd.read_csv(tables_path, encoding="utf-8-sig"))
    return cutoffs, dist_map, tables


def run(cutoffs: pd.DataFrame, dist_map: pd.DataFrame,
        tables: pd.DataFrame) -> pd.DataFrame:
    cut = cutoffs.reset_index(drop=True).copy()
    cut["combo_main"] = cut["combo_main"].astype(str).str.strip()
    dist_map = dist_map.copy()
    dist_map["combo"] = dist_map["combo"].str.strip()

    key = dist_map.set_index(["year", "program_id", "combo"])
    ids = key["dist_id"].to_dict()
    main_flags = key["is_main"].to_dict()
    cut["is_main"] = [
        int(main_flags.get((int(y), p, combo), 0))
        for y, p, combo in zip(cut["year"], cut["program_id"], cut["combo_main"])
    ]
    by_program_year = {
        k: g for k, g in cut.groupby(["program_id", "year"], sort=False)
    }
    table_groups = {
        (int(y), str(dist_id)): group
        for (y, dist_id), group in tables.groupby(["year", "dist_id"], sort=False)
    }

    rows = []
    for r in cut[cut["year"].isin(FORECAST_YEARS)].itertuples(index=False):
        year = int(r.year)
        combo = r.combo_main
        dist_id = ids.get((year, r.program_id, combo))
        current_table = table_groups.get((year, str(dist_id))) if dist_id is not None else None
        if current_table is None:
            raise ValueError(f"Missing current percentile table: {year}, {r.program_id}, {combo}")

        prev, prev_combo = pick_prev(
            by_program_year.get((r.program_id, year - 1), pd.DataFrame()), combo
        )
        if prev is None:
            raise ValueError(f"Missing previous cutoff: {year}, {r.program_id}, {combo}")

        prev2, prev2_combo = pick_prev(
            by_program_year.get((r.program_id, year - 2), pd.DataFrame()), combo
        )

        actual_30 = float(r.cutoff) * 30 / float(r.scale)
        prev_30 = float(prev["cutoff"]) * 30 / float(prev["scale"])
        if year == 2022:
            prev2_30 = prev_30
            status = "short_history"
            prev2_combo = pd.NA
            prev2_cutoff = pd.NA
            prev2_scale = pd.NA
        else:
            if prev2 is None:
                raise ValueError(f"Missing t-2 cutoff and main row: {year}, {r.program_id}, {combo}")
            prev2_30 = float(prev2["cutoff"]) * 30 / float(prev2["scale"])
            prev2_cutoff = float(prev2["cutoff"])
            prev2_scale = float(prev2["scale"])
            fallbacks = []
            if prev_combo != combo:
                fallbacks.append("prev")
            if prev2_combo != combo:
                fallbacks.append("prev2")
            status = "fallback_main_" + "_".join(fallbacks) if fallbacks else "ok"

        for method in METHODS:
            forecast_30 = prev_30 if method == "LAST_YEAR" else (prev_30 + prev2_30) / 2
            forecast_30 = round(forecast_30, 4)
            pred = round(forecast_30 * float(r.scale) / 30, 4)
            actual_30_rounded = round(actual_30, 4)
            p_err = score_to_p(current_table, pred) - score_to_p(current_table, float(r.cutoff))
            method_status = status if method == "AVG2" else (
                "fallback_main_prev" if prev_combo != combo else "ok"
            )
            rows.append({
                "method": method,
                "year": year,
                "program_id": r.program_id,
                "combo": combo,
                "is_main": int(r.is_main),
                "pred": pred,
                "pred_30": forecast_30,
                "actual_30": actual_30_rounded,
                "err_30": round(forecast_30 - actual_30_rounded, 4),
                "p_err": round(p_err, 6),
                "university": r.university,
                "program_name": r.program_name,
                "field": r.field,
                "scale": float(r.scale),
                "cutoff": float(r.cutoff),
                "dist_id": dist_id,
                "prev_combo": prev_combo,
                "prev_cutoff": float(prev["cutoff"]),
                "prev_scale": float(prev["scale"]),
                "prev2_combo": prev2_combo,
                "prev2_cutoff": prev2_cutoff,
                "prev2_scale": prev2_scale,
                "formula_change": int(r.formula_change),
                "flag_cert": int(r.flag_cert),
                "combo_offset": r.combo_offset,
                "status": method_status,
            })

    return (pd.DataFrame(rows, columns=OUT_COLUMNS)
            .sort_values(["program_id", "year", "combo", "method"], kind="stable")
            .reset_index(drop=True))


def check(fc: pd.DataFrame, pm: pd.DataFrame) -> None:
    """Validate row coverage and consistency with PM evaluation rows."""
    if len(fc) != 414:
        raise AssertionError(f"Expected 414 baseline rows, got {len(fc)}")
    counts = fc.groupby(["method", "year"]).size()
    if len(counts) != 10 or not (counts == [37, 37, 36, 57, 40] * 2).all():
        raise AssertionError(f"Unexpected method/year row counts:\n{counts}")
    main_counts = fc[fc["is_main"] == 1].groupby(["method", "year"]).size()
    if len(main_counts) != 10 or not (main_counts == 36).all():
        raise AssertionError(f"Expected 36 main rows per method/year:\n{main_counts}")
    if fc[METRICS].isna().any().any():
        missing = fc[METRICS].isna().sum()
        raise AssertionError(f"Missing forecast metrics:\n{missing[missing > 0]}")

    keys = ["year", "program_id", "combo"]
    expected = pm[keys + ["is_main", "actual_30"]].drop_duplicates(keys)
    merged = fc.merge(expected, on=keys, suffixes=("", "_pm"), validate="many_to_one")
    if len(merged) != len(fc):
        raise AssertionError("Baseline rows do not all match PM rows")
    if not (merged["is_main"] == merged["is_main_pm"]).all():
        raise AssertionError("is_main differs from forecasts_pm.csv")
    if not (merged["actual_30"].sub(merged["actual_30_pm"]).abs() < 0.0001).all():
        raise AssertionError("actual_30 differs from forecasts_pm.csv")

    last_year = fc[fc["method"] == "LAST_YEAR"].merge(
        pm[keys + ["prev_cutoff", "prev_scale"]], on=keys,
        suffixes=("", "_pm"), validate="one_to_one",
    )
    expected_prev_30 = last_year["prev_cutoff"] * 30 / last_year["prev_scale"]
    mismatch = last_year["pred_30"].sub(expected_prev_30).abs() >= 0.0001
    if mismatch.any():
        example = last_year.loc[mismatch, keys + ["pred_30", "prev_cutoff", "prev_scale"]].head()
        raise AssertionError(f"LAST_YEAR pred_30 differs from PM prior cutoff:\n{example}")
    print("All baseline checks passed.")


def report(fc: pd.DataFrame) -> None:
    main = fc[fc["is_main"] == 1]
    mae = main.groupby(["method", "year"])["err_30"].apply(
        lambda values: round(values.abs().mean(), 3)
    )
    print("MAE (30-pt, main rows) by method/year:")
    print(mae.unstack("year").to_string())

    eval_main = main[main["year"].between(2023, 2026)]
    changed = eval_main[eval_main["formula_change"] == 1]
    print("Formula-change main-row MAE (2023-2026):")
    print(changed.groupby(["method", "year"])["err_30"].agg(
        n="size", mae=lambda values: round(values.abs().mean(), 3)
    ).to_string())
    print("Status counts by method:")
    print(fc.groupby(["method", "status"]).size().to_string())


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate LAST_YEAR and AVG2 baselines")
    parser.add_argument("--cutoffs", type=Path, default=DEFAULT_CUTOFFS)
    parser.add_argument("--dist-map", type=Path, default=DEFAULT_DIST_MAP)
    parser.add_argument("--tables", type=Path, default=DEFAULT_TABLES)
    parser.add_argument("--pm", type=Path, default=DEFAULT_PM)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--check", action="store_true",
                        help="validate output against forecasts_pm.csv")
    args = parser.parse_args(argv)

    cutoffs, dist_map, tables = load(args.cutoffs, args.dist_map, args.tables)
    forecasts = run(cutoffs, dist_map, tables)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    forecasts.to_csv(args.out, index=False, encoding="utf-8-sig")
    print(f"Wrote {args.out} ({len(forecasts)} rows)")
    report(forecasts)
    if args.check:
        pm = pd.read_csv(args.pm, encoding="utf-8-sig")
        check(forecasts, pm)


if __name__ == "__main__":
    main()
