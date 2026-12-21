"""Load, cache and validate data/app/ (requirements V4: 2.2, 2.3, N2, N3, N7).

Read-only: this module filters, joins and reshapes exported numbers. It never recomputes a
forecast, metric, percentile or scale conversion, and imports nothing from src/.

Every loader raises DataError (file + problem) instead of returning placeholder numbers, so the
page can stop only the feature that needs that file.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import json
import logging
from pathlib import Path

import pandas as pd

try:
    from app.ui_constants import METHOD_ORDER, combo_label
except ModuleNotFoundError:  # when app/ is on sys.path
    from ui_constants import METHOD_ORDER, combo_label

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "app"

METHODS = ["B1", "B2", "PM", "Ridge", "Hybrid"]
STATUSES = {"clamped", "fallback_main_prev", "ok", "ok_combo_switch"}
ML_METHODS = {"Ridge", "Hybrid"}
ML_FIRST_YEAR = 2024
TEST_YEARS = [2023, 2024, 2025, 2026]
HISTORY_YEARS = list(range(2021, 2027))
TIE_TOL = 1e-9  # ties on unrounded |error|: only float noise counts as equal

SCHEMAS: dict[str, list[str]] = {
    "forecasts.parquet": [
        "method", "year", "program_id", "combo", "is_main", "pred", "pred_30", "actual_30",
        "err_30", "abs_err_30", "within05", "p_err", "clamped", "university", "program_name",
        "field", "scale", "cutoff", "dist_id", "p_actual", "p_actual_clamped", "formula_change",
        "flag_cert", "combo_offset", "status", "flag_composite", "prev_year", "prev_combo",
        "prev_cutoff", "prev_scale", "p_prev", "prev_dist_id", "p_shift", "formula_change_any"],
    "cutoffs.parquet": [
        "year", "program_id", "university", "program_name", "field", "combo_main", "combos",
        "row_type", "cutoff", "scale", "cutoff_30", "formula", "formula_change",
        "formula_change_any", "flag_cert", "combo_offset", "source_url", "note"],
    "percentile_tables.parquet": ["year", "dist_id", "score", "n_ge", "n_eq", "p_upper", "N"],
    "results.csv": ["analysis", "test_set", "subset", "period", "year", "field", "method",
                    "metric", "value", "ci_lo", "ci_hi", "significant", "n"],
    "rq2_mae_by_year.csv": ["year", "method", "n", "MAE", "within05", "bias", "ci_lo", "ci_hi",
                            "significant"],
    "rq2_by_combo.csv": ["year", "combo_group", "method", "n", "abs_dlogN", "d_mean",
                         "d_top10", "MAE", "bias"],
    "rq2_regression.csv": ["sample", "method", "year", "n_rows", "n_groups", "x_range", "slope",
                           "intercept"],
    "rq2_rows.csv": [
        "method", "year", "program_id", "university", "program_name", "field", "combo",
        "is_main", "err_30", "prev_dist_id", "N_t", "mean_t", "top10_t", "N_prev",
        "mean_prev", "top10_prev", "dlogN", "abs_dlogN", "d_mean", "d_top10", "dist_id",
        "combo_group", "abs_err"],
    "rq2_combo_stats.csv": ["year", "dist_id", "combo", "scale", "N", "mean_30", "top10_30"],
    "rq3_summary.csv": ["analysis", "test_set", "subset", "period", "year", "field", "method",
                        "metric", "value", "ci_lo", "ci_hi", "significant", "n"],
    "rq3_coef_importance.csv": ["Hybrid", "Ridge"],  # index column = feature name
    "rq1_stability.csv": ["grouping", "group", "n", "abs_shift_from", "abs_shift_to",
                          "B1", "B2", "PM", "PM_beats_B1", "PM_beats_B2"],
}
INDEX_COL = {"rq3_coef_importance.csv": 0}  # written with an unnamed index column
LOGGER = logging.getLogger(__name__)


class DataError(Exception):
    """A data/app/ file is missing, unreadable or has the wrong schema."""

    def __init__(self, file: str, problem: str):
        self.file, self.problem = file, problem
        super().__init__(f"data/app/{file}: {problem}")


@dataclass(frozen=True)
class LoadResult:
    data: pd.DataFrame | dict | None
    error: str | None = None


def get_data_dir() -> Path:
    return DATA_DIR


# ---------------------------------------------------------------------------
# loading (cached)
# ---------------------------------------------------------------------------
def _export_stamp(data_dir: Path | None = None) -> int:
    """Changes whenever the export is re-run (metadata.json is rewritten last on every export).
    Passed to the cached loaders so a new export invalidates the cache without a restart."""
    resolved = data_dir if data_dir is not None else get_data_dir()
    try:
        return (resolved / "metadata.json").stat().st_mtime_ns
    except FileNotFoundError:
        return 0


def _file_stamp(path: Path) -> int:
    try:
        return path.stat().st_mtime_ns
    except FileNotFoundError:
        return 0


def validate_categories(df: pd.DataFrame) -> list[str]:
    """Return non-blocking diagnostics for unknown forecast method/status categories."""
    diagnostics = []
    for column, allowed in (("method", set(METHOD_ORDER)), ("status", STATUSES)):
        if column not in df.columns:
            continue
        unexpected = sorted(
            {str(value) for value in df[column].dropna() if str(value) not in allowed}
        )
        if unexpected:
            diagnostics.append(
                f"data/app/forecasts.parquet: unexpected {column} value(s): "
                f"{', '.join(unexpected)}"
            )
    return diagnostics


def _read_metadata() -> dict:
    data_dir = get_data_dir()
    return _load_metadata(str(data_dir), _export_stamp(data_dir))


def load_metadata() -> LoadResult:
    try:
        return LoadResult(data=_read_metadata(), error=None)
    except DataError as e:
        return LoadResult(data=None, error=str(e))


@lru_cache(maxsize=16)
def _load_metadata(data_dir_str: str, stamp: int) -> dict:
    path = Path(data_dir_str) / "metadata.json"
    if not path.exists():
        raise DataError("metadata.json", "missing – run `python src/export_app.py` first")
    try:
        meta = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise DataError("metadata.json", f"not valid JSON ({e})") from e
    for k in ("commit", "exported_at", "n_rows", "pipeline_check"):
        if k not in meta:
            raise DataError("metadata.json", f"missing key '{k}'")
    if meta["pipeline_check"] != "passed":
        raise DataError("metadata.json", f"pipeline_check is '{meta['pipeline_check']}', not 'passed'")
    return meta


def load(name: str) -> pd.DataFrame:
    """Load one data/app/ file, check columns and the row count recorded in metadata.json.
    Cached per export and file mtime: re-running export_app.py invalidates the cache."""
    data_dir = get_data_dir()
    return _load(name, str(data_dir), _export_stamp(data_dir), _file_stamp(data_dir / name))


@lru_cache(maxsize=32)
def _load(name: str, data_dir_str: str, stamp: int, file_stamp: int) -> pd.DataFrame:
    if name not in SCHEMAS:
        raise DataError(name, "not a file listed in requirements section 2.2")
    path = Path(data_dir_str) / name
    if not path.exists():
        raise DataError(name, "missing – run `python src/export_app.py`")
    try:
        if name.endswith(".parquet"):
            df = pd.read_parquet(path)
        else:
            df = pd.read_csv(path, encoding="utf-8-sig", index_col=INDEX_COL.get(name),
                             dtype={"year": str} if name in ("results.csv", "rq3_summary.csv")
                             else None)
            if name in INDEX_COL:
                df.index.name = "feature"
    except Exception as e:  # noqa: BLE001 – surface any read error with the file name
        raise DataError(name, f"could not be read ({type(e).__name__}: {e})") from e

    missing = [c for c in SCHEMAS[name] if c not in df.columns]
    if missing:
        raise DataError(name, f"missing column(s) {', '.join(missing)}")
    if name == "forecasts.parquet":
        key_cols = ["method", "year", "program_id", "combo"]
        if df.duplicated(key_cols).any():
            raise DataError(name, f"duplicate key(s) on ({', '.join(key_cols)})")
    expected = _load_metadata(data_dir_str, stamp)["n_rows"].get(name)
    if expected is not None and expected != len(df):
        raise DataError(name, f"{len(df)} rows, metadata.json says {expected} – re-run the export")
    if name == "forecasts.parquet":
        for diagnostic in validate_categories(df):
            LOGGER.warning("%s", diagnostic)
    return df


def _load_result(name: str) -> LoadResult:
    try:
        return LoadResult(data=load(name), error=None)
    except DataError as e:
        return LoadResult(data=None, error=str(e))


def load_forecasts() -> LoadResult:
    return _load_result("forecasts.parquet")


def load_cutoffs() -> LoadResult:
    return _load_result("cutoffs.parquet")


def load_percentile_tables() -> LoadResult:
    return _load_result("percentile_tables.parquet")


def load_results() -> LoadResult:
    return _load_result("results.csv")


def load_rq2_bundle() -> dict[str, LoadResult]:
    return {
        "mae_by_year": _load_result("rq2_mae_by_year.csv"),
        "by_combo": _load_result("rq2_by_combo.csv"),
        "regression": _load_result("rq2_regression.csv"),
        "rows": _load_result("rq2_rows.csv"),
        "combo_stats": _load_result("rq2_combo_stats.csv"),
    }


def load_rq1_stability() -> LoadResult:
    return _load_result("rq1_stability.csv")


def load_rq3_bundle() -> dict[str, LoadResult]:
    return {
        "summary": _load_result("rq3_summary.csv"),
        "coef_importance": _load_result("rq3_coef_importance.csv"),
    }


# ---------------------------------------------------------------------------
# F1 – linked filters
# ---------------------------------------------------------------------------
def universities(fc: pd.DataFrame) -> list[str]:
    return sorted(fc["university"].unique())


def programs(fc: pd.DataFrame, university: str) -> pd.DataFrame:
    """program_id + program_name for one university, sorted by name."""
    p = fc.loc[fc["university"] == university, ["program_id", "program_name"]]
    return p.drop_duplicates("program_id").sort_values("program_name").reset_index(drop=True)


def combos(fc: pd.DataFrame, program_id: str) -> pd.DataFrame:
    """Combinations of a program, main first. Columns: combo, is_main, label.
    A combination counts as main if it is main in any test year."""
    c = (fc[fc["program_id"] == program_id].groupby("combo")["is_main"].max()
         .reset_index().sort_values(["is_main", "combo"], ascending=[False, True]))
    c["label"] = c.apply(
        lambda row: combo_label(row["combo"])
        + (" (alternate)" if row["is_main"] != 1 else ""),
        axis=1,
    )
    return c.reset_index(drop=True)


def years(fc: pd.DataFrame, program_id: str, combo: str) -> list[int]:
    y = fc.loc[(fc["program_id"] == program_id) & (fc["combo"] == combo), "year"]
    return sorted(int(v) for v in y.unique())


# ---------------------------------------------------------------------------
# F2 – forecast table for one row
# ---------------------------------------------------------------------------
def row_forecasts(
    forecasts_df: pd.DataFrame,
    *,
    year: int,
    program_id: str,
    combo: str,
) -> pd.DataFrame:
    """All methods' rows for one (year, program_id, combo), ordered by METHOD_ORDER."""
    mask = (
        (forecasts_df["year"] == year)
        & (forecasts_df["program_id"] == program_id)
        & (forecasts_df["combo"] == combo)
    )
    sliced = forecasts_df.loc[mask].copy()
    order = {m: i for i, m in enumerate(METHOD_ORDER)}
    return sliced.sort_values(
        "method",
        key=lambda s: s.map(lambda m: order.get(m, len(METHOD_ORDER))),
        kind="stable",
    ).reset_index(drop=True)


def na_reason(method: str, year: int, is_main: int | None) -> str:
    if method in ML_METHODS and year < ML_FIRST_YEAR:
        return f"No forecast: {method} starts in {ML_FIRST_YEAR} (only 1 training year for {year})"
    if is_main == 0:
        return f"No forecast: {method} does not forecast this alternate combination in {year}"
    return f"No forecast from {method} for this row"


# ---------------------------------------------------------------------------
# F3 – cutoff history
# ---------------------------------------------------------------------------
def actual_history(cutoffs: pd.DataFrame, program_id: str, combo: str) -> pd.DataFrame:
    """Actual cutoff of one (program, combination) for 2021–2026, one row per year.

    cutoffs_clean has two row types: `per_combo` (combo_main is the row's own combination) and
    `shared` (one cutoff for every combination in `combos`). A per_combo row wins over a shared
    one. Years with no cutoff stay as NaN rows so charts break the line instead of bridging it.
    Columns: year, cutoff, scale, cutoff_30, formula_change, source_url.
    """
    c = cutoffs[cutoffs["program_id"] == program_id]
    per = c[(c["row_type"] == "per_combo") & (c["combo_main"] == combo)]
    shared = c[(c["row_type"] == "shared")
               & c["combos"].fillna("").str.split("|").apply(lambda xs: combo in xs)]
    shared = shared[~shared["year"].isin(per["year"])]
    h = pd.concat([per, shared])
    if h["year"].duplicated().any():
        raise DataError("cutoffs.parquet",
                        f"several cutoffs for {program_id} {combo} in one year")
    cols = ["year", "cutoff", "scale", "cutoff_30", "formula_change", "source_url"]
    grid = pd.DataFrame({"year": HISTORY_YEARS})
    return grid.merge(h[cols], on="year", how="left", validate="one_to_one")


def forecast_history(fc: pd.DataFrame, program_id: str, combo: str) -> pd.DataFrame:
    """Forecasts of every method for 2023–2026 in long form, one row per (method, year), with
    NaN where a method has no forecast (so lines are never drawn across missing years).
    Columns: method, year, pred, pred_30, scale, err_30."""
    f = fc[(fc["program_id"] == program_id) & (fc["combo"] == combo)]
    grid = pd.MultiIndex.from_product([METHODS, TEST_YEARS], names=["method", "year"]).to_frame(index=False)
    cols = ["method", "year", "pred", "pred_30", "scale", "err_30"]
    return grid.merge(f[cols], on=["method", "year"], how="left", validate="one_to_one")


# ---------------------------------------------------------------------------
# F4 – Percentile Mapping inputs
# ---------------------------------------------------------------------------
def pm_row(fc: pd.DataFrame, year: int, program_id: str, combo: str) -> pd.Series | None:
    r = row_forecasts(fc, year=year, program_id=program_id, combo=combo)
    r = r[r["method"] == "PM"]
    return r.iloc[0] if len(r) else None


# ---------------------------------------------------------------------------
# F7 – RQ2 (stored numbers only: no correlation or regression is computed here)
# ---------------------------------------------------------------------------
RQ2_X_RANGE_MIN = 0.05  # below this the slope is unstable (requirements F7.2)


def rq2_mae_lines(mae_by_year: pd.DataFrame) -> pd.DataFrame:
    """F7.1 per-method MAE by test year (B1, PM). These rows carry no CI in the export."""
    return mae_by_year[~mae_by_year["method"].str.contains("-", regex=False)].reset_index(drop=True)


def rq2_mae_diff(mae_by_year: pd.DataFrame) -> pd.DataFrame:
    """F7.1 PM − B1 MAE difference per year, with its bootstrap CI."""
    return mae_by_year[mae_by_year["method"].str.contains("-", regex=False)].reset_index(drop=True)


def rq2_slopes(reg: pd.DataFrame) -> pd.DataFrame:
    """Stored slopes with an `interpretable` flag: main sample, 2025, x_range ≥ 0.05."""
    r = reg.copy()
    r["interpretable"] = ((r["sample"] == "all") & (r["year"] == 2025)
                          & (r["x_range"] >= RQ2_X_RANGE_MIN))
    return r


