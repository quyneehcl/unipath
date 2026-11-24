"""Step 4 – Percentile Mapping (Methodology 4).

Usage:
    python src/pm.py [--cutoffs CSV] [--dist-map CSV] [--tables PARQUET|CSV] [--out CSV]

For every row of cutoffs_clean.csv in year t (2022–2026):
    1. take last year's cutoff C_{t-1} of the same program and combo;
    2. p = p_upper of C_{t-1} in last year's distribution of that combo;
    3. forecast = score with the same p_upper in this year's distribution,
       rounded to 2 decimals.
Which distribution belongs to which (year, program, combo) comes from step 3's
dist_map.csv, so this script never rebuilds dist_id strings itself.

Both lookups interpolate linearly between neighbouring score levels (decision
23/11), so they are exact inverses: at a score level candidates actually have,
score -> p is exactly the mid-rank P(X > s) + 0.5 P(X = s).

No leakage: the forecast for year t uses only C_{t-1} and the score
distributions of t-1 and t. The actual cutoff of year t is copied into the
output only for evaluation: actual_30, err_30 = pred_30 - actual_30,
p_err = p_t(pred) - p_t(actual) (MAE in percentile, Methodology 6.3), and
p_actual = p_t(C_t), p_shift = p_actual - p_prev (percentile stability, 7.1).
These columns are computed after the forecast.

Input  data/processed/cutoffs_clean.csv          (step 2a)
       data/processed/dist_map.csv               (step 3: year, program_id, combo, dist_id, is_main)
       data/processed/percentile_tables.parquet  (step 3: year, dist_id, score, n_ge, n_eq, p_upper, N)
Output data/processed/forecasts_pm.csv
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
DEFAULT_CUTOFFS = PROCESSED / "cutoffs_clean.csv"
DEFAULT_DIST_MAP = PROCESSED / "dist_map.csv"
DEFAULT_TABLES = PROCESSED / "percentile_tables.parquet"
DEFAULT_OUT = PROCESSED / "forecasts_pm.csv"

TABLE_COLUMNS = ["year", "dist_id", "score", "n_ge", "n_eq", "p_upper", "N"]
MAP_COLUMNS = ["year", "program_id", "combo", "dist_id", "is_main"]

# 2022 rows are Hybrid training data only (Methodology 5.5); test years are
# 2023–2026 for PM vs baselines (RQ1) and 2024–2026 when ML is compared (RQ3).
FORECAST_YEARS = range(2022, 2027)

# Composite-score rows of 2026 (HCMUS, SPKT) are forecast like any other row and stay in
# the main results; step 6 drops them only in the robustness check (decision 17/11,
# Methodology 6.6b), found with year == 2026 and these two universities.
# Program-years where the school derived the non-main combos from the main one with the
# Ministry's percentile table (decision 24/11): PM on them is circular. They are still
# forecast, but get status "ok_derived_combo" so any analysis of non-main rows can drop them.
DERIVED_COMBOS = {("ĐH KHTN – ĐHQG-HCM (HCMUS)", 2025): "A00"}

METHOD = "PM"

# Shared columns agreed for forecasts_* files (step 6 stacks them with pd.concat):
#   method, pred, pred_30, actual_30, err_30, p_err
# err_30 = pred_30 - actual_30;  p_err = p_t(pred) - p_t(actual), both in year t's distribution.
OUT_COLUMNS = [
    "method", "year", "program_id", "university", "program_name", "field", "combo", "is_main",
    "scale", "status",
    "pred", "pred_30", "actual_30", "err_30", "p_err",
    # PM-specific
    "prev_year", "prev_combo", "prev_cutoff", "prev_scale", "p_prev", "clamped",
    "flag_cert", "formula_change", "formula_change_any", "dist_id", "prev_dist_id",
    # evaluation only, never used to forecast
    "cutoff", "p_actual", "p_shift", "p_actual_clamped",
]


# ---------------------------------------------------------------------------
# Lookups
# ---------------------------------------------------------------------------
@dataclass
class Dist:
    """One percentile table: score levels ascending, p_upper descending."""
    score: np.ndarray
    p: np.ndarray

    @classmethod
    def from_table(cls, t: pd.DataFrame) -> "Dist":
        t = t.sort_values("score")
        score, p = t["score"].to_numpy(float), t["p_upper"].to_numpy(float)
        if len(score) == 0:
            raise ValueError("empty table")
        if np.any(np.diff(score) <= 0) or np.any(np.diff(p) >= 0):
            raise ValueError("table must have unique scores and strictly decreasing p_upper")
        return cls(score, p)

    def score_to_p(self, c: float) -> tuple[float, bool]:
        """p_upper of score c (interpolated). Returns (p, clamped)."""
        clamped = bool(c < self.score[0] or c > self.score[-1])
        return float(np.interp(c, self.score, self.p)), clamped

    def p_to_score(self, p: float) -> tuple[float, bool]:
        """Score whose p_upper is p (interpolated). Returns (score, clamped)."""
        p_asc, s_desc = self.p[::-1], self.score[::-1]
        clamped = bool(p < p_asc[0] or p > p_asc[-1])
        return float(np.interp(p, p_asc, s_desc)), clamped


def score_to_p(table: pd.DataFrame, c: float) -> float:
    """p_upper of score c in one percentile table (linear interpolation, clamped)."""
    return Dist.from_table(table).score_to_p(c)[0]


def p_to_score(table: pd.DataFrame, p: float) -> float:
    """Score whose p_upper is p in one percentile table (linear interpolation, clamped)."""
    return Dist.from_table(table).p_to_score(p)[0]


def load_tables(path: Path) -> dict[tuple[int, str], Dist]:
    t = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path, encoding="utf-8-sig")
    missing = set(TABLE_COLUMNS) - set(t.columns)
    assert not missing, f"percentile table missing columns {missing}"
    return {(int(y), str(d)): Dist.from_table(g) for (y, d), g in t.groupby(["year", "dist_id"])}


def load_dist_map(path: Path) -> pd.DataFrame:
    m = pd.read_csv(path, encoding="utf-8-sig", dtype={"dist_id": str})
    missing = set(MAP_COLUMNS) - set(m.columns)
    assert not missing, f"dist_map missing columns {missing}"
    m["combo"] = m["combo"].str.strip()
    dup = m[m.duplicated(["year", "program_id", "combo"], keep=False)]
    assert dup.empty, f"dist_map has duplicate (year, program_id, combo):\n{dup}"
    n_main = m.groupby(["year", "program_id"])["is_main"].sum()
    bad = n_main[n_main != 1]
    assert bad.empty, f"dist_map must have exactly one is_main = 1 per (year, program_id):\n{bad}"
    return m


def percentile_map(c_prev: float, d_prev: Dist, d_curr: Dist) -> tuple[float, float, bool]:
    """C_{t-1} -> (p_{t-1}, forecast C_t rounded to 2 dp, clamped)."""
    p, c1 = d_prev.score_to_p(c_prev)
    s, c2 = d_curr.p_to_score(p)
    return p, round(s, 2), c1 or c2


# ---------------------------------------------------------------------------
# Rows
# ---------------------------------------------------------------------------
def pick_prev(prev_rows: pd.DataFrame, combo: str):
    """Last year's row for `combo` and the combo to read last year's cutoff on.

    Preference: a row whose main combo is `combo`; then a shared row that lists
    `combo`; otherwise last year's main row (its main combo is used, so the
    mapping goes from that combo's distribution to this year's `combo`).
    """
    if prev_rows.empty:
        return None, None
    own = prev_rows[prev_rows["combo_main"] == combo]
    if len(own):
        return own.iloc[0], combo
    listed = prev_rows[prev_rows["combos"].str.split("|").apply(lambda cs: combo in cs)]
    if len(listed):
        return listed.iloc[0], combo
    main = prev_rows[prev_rows["is_main"] == 1]
    ref = main.iloc[0] if len(main) else prev_rows.iloc[0]
    return ref, ref["combo_main"]


def run(cutoffs: pd.DataFrame, dist_map: pd.DataFrame, tables: dict) -> pd.DataFrame:
    """dist_map is the only place that defines the main row (step 3, decision 23/11):
    is_main = 1 for the combo_main of the program-year's main row."""
    cut = cutoffs.reset_index(drop=True).copy()
    key = dist_map.set_index(["year", "program_id", "combo"])
    cut["is_main"] = [int(key["is_main"].get((y, p, c), 0))
                      for y, p, c in zip(cut["year"], cut["program_id"], cut["combo_main"])]
    ids = key["dist_id"].to_dict()
    by_py = {k: g for k, g in cut.groupby(["program_id", "year"], sort=False)}

    rows = []
    for r in cut[cut["year"].isin(FORECAST_YEARS)].itertuples(index=False):
        t, combo = int(r.year), r.combo_main
        out = {c: getattr(r, c, pd.NA) for c in
               ("year", "program_id", "university", "program_name", "field", "is_main",
                "scale", "flag_cert", "formula_change", "formula_change_any",
                "cutoff")}
        out["actual_30"] = r.cutoff_30
        out.update(method=METHOD, combo=combo, prev_year=t - 1, clamped=0)

        def done(status, **kw):
            out.update(status=status, **kw)
            rows.append(out)

        prev_row, prev_combo = pick_prev(by_py.get((r.program_id, t - 1), pd.DataFrame()), combo)
        if prev_row is None:
            done("no_prev_row"); continue
        out.update(prev_combo=prev_combo, prev_cutoff=prev_row["cutoff"], prev_scale=prev_row["scale"])

        dist_id = ids.get((t, r.program_id, combo))
        prev_dist_id = ids.get((t - 1, r.program_id, prev_combo))
        out.update(dist_id=dist_id, prev_dist_id=prev_dist_id)
        if dist_id is None or prev_dist_id is None:
            done("missing_in_dist_map"); continue
        d_curr, d_prev = tables.get((t, dist_id)), tables.get((t - 1, prev_dist_id))
        if d_curr is None or d_prev is None:
            done("missing_dist"); continue

        p, fc, clamped = percentile_map(float(prev_row["cutoff"]), d_prev, d_curr)
        fc30 = round(fc * 30 / r.scale, 4)
        # Evaluation only (Methodology 6.3 MAE in percentile, 7.1 percentile stability):
        # p_actual = p_t(C_t), the actual cutoff's position in this year's distribution.
        # Computed after the forecast and never fed back into it.
        p_act, act_clamped = d_curr.score_to_p(float(r.cutoff))
        p_pred, _ = d_curr.score_to_p(fc)  # = p_prev up to the 2-dp rounding of the forecast
        main_combo = DERIVED_COMBOS.get((r.university, t))
        if main_combo is not None and combo != main_combo:
            status = "ok_derived_combo"
        else:
            status = "ok" if prev_combo == combo else "ok_combo_switch"
        done(status,
             p_prev=round(p, 6), pred=fc, pred_30=fc30, clamped=int(clamped),
             err_30=round(fc30 - r.cutoff_30, 4), p_err=round(p_pred - p_act, 6),
             p_actual=round(p_act, 6), p_shift=round(p_act - p, 6),
             p_actual_clamped=int(act_clamped))

    out = pd.DataFrame(rows).reindex(columns=OUT_COLUMNS)
    return out.sort_values(["program_id", "year", "is_main"], ascending=[True, True, False],
                           kind="stable").reset_index(drop=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Step 4 – Percentile Mapping")
    ap.add_argument("--cutoffs", type=Path, default=DEFAULT_CUTOFFS)
    ap.add_argument("--dist-map", type=Path, default=DEFAULT_DIST_MAP)
    ap.add_argument("--tables", type=Path, default=DEFAULT_TABLES)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args(argv)

    cutoffs = pd.read_csv(args.cutoffs, encoding="utf-8-sig")
    fc = run(cutoffs, load_dist_map(args.dist_map), load_tables(args.tables))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fc.to_csv(args.out, index=False, encoding="utf-8-sig")

    print(f"wrote {args.out} ({len(fc)} rows)")
    print("status:", fc["status"].value_counts().to_dict())
    ok = fc[fc["status"].str.startswith("ok")]
    if len(ok):
        print(f"clamped: {int(ok['clamped'].sum())} rows; actual cutoff outside this year's table: "
              f"{int(ok['p_actual_clamped'].sum())} rows")
        main_ok = ok[ok["is_main"] == 1]
        print("MAE (30-pt, main rows) by year:",
              main_ok.groupby("year")["err_30"].apply(lambda e: round(e.abs().mean(), 3)).to_dict())
        print("Percentile shift |p_actual - p_prev| (main rows) by year:",
              main_ok.groupby("year")["p_shift"].apply(lambda e: round(e.abs().mean(), 4)).to_dict())
        print("n main rows by year:", main_ok.groupby("year").size().to_dict())
    miss = fc[fc["status"].isin(["missing_in_dist_map", "missing_dist"])]
    if len(miss):
        print(f"\n{len(miss)} rows without a distribution, e.g.:")
        print(miss[["year", "program_id", "combo", "status", "dist_id", "prev_dist_id"]]
              .head(10).to_string(index=False))


if __name__ == "__main__":
    main()
