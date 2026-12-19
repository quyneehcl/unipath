# Spec: `tab1-program-explorer` — By-Program Explorer (F1–F5) — V5

## Assumptions
1. **Percentile curve deviation threshold (F4):** "off the curve by more than rounding" is evaluated as `abs(pred - curve_score_at_p_prev) > 0.02` on year `t`'s native score scale (to be confirmed against `forecasts_pm.csv`).
2. **Exact column names for `percentile_tables.parquet`:** Assumed to contain `(year, dist_id, score, p_upper)` (plus optional `n` / `count`); loader validates exact names once P0 exports are available.
3. **Warning aggregation (F5):** For a selected `(year, program_id, combo)`, row-level flags (`is_main`, `formula_change`, `flag_cert`, `flag_composite`, `p_actual_clamped`) are read from any available method row for that key (consistent across methods), while `clamped == 1` and `status in {"ok_combo_switch", "fallback_main_prev"}` are checked **across all 5 method rows** so e.g. `[Method]'s forecast is outside the range of the percentile table` lists every clamped method cleanly.

## Objective
Enable users (evaluators, demo audience, researchers) to inspect any individual `(University, Program, Combination, Test year)` backtest case in Tab 1 (`By program`):
- Filter cleanly down to valid records (`F1`).
- See all data-quality and modeling caveats immediately (`F5`).
- Compare all 5 methods (`B1`, `B2`, `PM`, `Ridge`, `Hybrid`) on a single row (`F2`).
- Trace multi-year cutoff and forecast trajectories 2021–2026 (`F3`).
- Understand step-by-step how Percentile Mapping transfers last year's top-share `p_prev` to year `t` (`F4`).

## Tech Stack & Dependencies
- Consumes `app-shell-data` (`load_forecasts`, `row_forecasts`, `load_cutoffs`, `load_percentile_tables`, `METHOD_ORDER`, `SERIES_COLORS`, `SERIES_STYLES`).
- Libraries: `streamlit`, `pandas`, `plotly`.

## Commands
```powershell
# Run Tab 1 unit tests (warnings, filter/table logic, and chart builders)
pytest tests/app/test_row_warnings.py tests/app/test_tab1_logic.py tests/app/test_tab1_charts.py -v
```

## Project Structure
```text
app/
├── row_warnings.py      # Pure column-driven warning builder (F5) — NOT warnings.py (avoids shadowing Python stdlib warnings)
├── tab1.py              # Tab 1 UI orchestration (F1 filters, F5 banner, F2 table, F3 & F4 layout)
└── charts.py            # Shared Plotly builders: build_cutoff_history_chart (F3), build_pm_mapping_chart (F4)
tests/
└── app/
    ├── test_row_warnings.py
    └── test_tab1_logic.py
```

## Code Style
- Keep all business/formatting logic (filter option cascading, tie-aware minimum `abs_err_30` computation, warning rule evaluation, F4 explanation text selection) in pure Python functions returning plain dicts/DataFrames/strings so they are 100% unit-testable without Streamlit runtime.

```python
def find_best_methods(rows: pd.DataFrame) -> set[str]:
    """Return all methods tied for minimum unrounded abs_err_30 among valid forecasts."""
    valid = rows.dropna(subset=["abs_err_30"])
    if valid.empty:
        return set()
    min_err = valid["abs_err_30"].min()
    return set(valid.loc[valid["abs_err_30"] == min_err, "method"])
```

## Functional Specifications by Feature

### F1 — Linked Filters
- Cascade order: **University → Program (`program_id` / `program_name`) → Combination (`combo`) → Test year (`2023–2026`)**.
- Each dropdown only shows values present in `forecasts.parquet` consistent with upstream selections.
- Preserve the user's prior selection in `st.session_state` whenever it remains valid after an upstream change; otherwise fall back cleanly to the first valid option.
- Combination display: list the `is_main == 1` combination first; label `is_main == 0` combinations with `" (non-main)"`.
- Initial app default on load: pick a `is_main == 1` row in `2024–2026` where all 5 methods (`B1, B2, PM, Ridge, Hybrid`) have non-null forecasts.

### F5 — Warnings Panel (`app/row_warnings.py`)
- Named `row_warnings.py` (never `warnings.py`, because Streamlit adds `app/` to `sys.path` and shadows Python's stdlib `warnings`, causing `ImportError`). Called as `row_warnings.build_warnings(data_loader.row_forecasts(...))`.
- Rendered directly above the F2 table whenever one or more conditions match (never hard-coded by university name):
  1. `is_main == 0` → Non-main combination set from main ± `combo_offset`; not counted in metrics.
  2. `formula_change == 1` → Formula or scale changed from prior year; Ridge/Hybrid not trained on this row, kept in test set.
  3. `flag_cert == 1` → Certificates converted into English score → PM may forecast too low for combinations with English.
  4. `flag_cert == 2` → Cutoff includes certificate bonus points, while the score distribution uses exam scores only; explain the basis mismatch without claiming a forecast direction.
  5. `flag_composite == 1` → 2026 composite admission score, not exam score only; dropped in robustness check.
  6. `p_actual_clamped == 1` → Cutoff above highest score in distribution; excluded from `MAE_p`, kept in `MAE` and `within ±0.5`.
  7. `clamped == 1` (for any method) → List every affected method: `"[Methods]'s forecast is outside the range of the percentile table."`
  8. `status` in `{"ok_combo_switch", "fallback_main_prev"}` → List affected methods / note that no row existed for this combination last year, so forecast uses last year's main combination.

### F2 — Forecast Table
- Always display 5 rows in fixed order: `B1`, `B2`, `PM`, `Ridge`, `Hybrid`.
- Columns: `Method`, `Forecast (original scale)`, `Actual (original scale)`, `Error (30-point scale)`, `Within ±0.5`.
- Format scores to 2 decimals (`pred`, `cutoff`, `err_30`); show original `scale` (`30` or `40`) clearly in column subheader or caption.
- Missing forecasts display `N/A` with explicit reason:
  - `Ridge` / `Hybrid` in `2023` → `"N/A (only 1 training year)"`
  - Non-main rows (`is_main == 0`) in `2023–2024` (or any missing method row) → `"N/A (no forecast)"`
- Highlight every method tied for smallest **unrounded** `abs_err_30` (never use color alone—include a badge/icon such as `★ Best on row`). If zero valid forecasts exist, highlight none.
- Fixed footnote below table: `"Error > 0 means the forecast is above the actual cutoff. The closest method on one row is not the best method over the whole test set."`

### F3 — Cutoff History Chart (`charts.build_cutoff_history_chart`)
- X-axis: integer years `2021–2026`. Y-axis: 30-point normalized scores (`cutoff_30` from `cutoffs.parquet`, `pred_30` from `forecasts.parquet`).
- Series:
  - `Actual`: `2021–2026`
  - `B1`, `B2`, `PM`: `2023–2026`
  - `Ridge`, `Hybrid`: `2024–2026`
- Missing years remain `None`/`NaN` with `connectgaps=False` (never interpolated or bridged).
- Fixed color + distinct line dash/marker per series; interactive legend toggling enabled.
- Tooltip displays: `year`, `method`, `original-scale score` (with `scale`), `30-point scale score`, and `err_30` (for forecast points).
- Conditional note on/under chart if any year for the selected program/combo has `scale == 40` or `formula_change == 1`: `"Converting to the 30-point scale does not make different formulas equivalent."`
- Display clickable link to `source_url` for the selected test year (or `"Source link unavailable"` if null/empty).

### F4 — Percentile Mapping Panel (`charts.build_pm_mapping_chart`)
- Driven strictly by the selected `PM` row: `prev_year`, `prev_combo`, `prev_cutoff`, `prev_scale`, `prev_dist_id`, `p_prev`, `year`, `combo`, `pred`, `cutoff`, `dist_id`, `scale`, `status`, `p_actual_clamped`, `clamped`, `flag_composite`.
- Layout: 2 side-by-side subplots sharing the Y-axis (`p_upper` formatted as `"Top p%"` where `0.05` = `5%`, **never** `1 - p`):
  - Left panel: `(prev_year, prev_dist_id)` on `prev_scale` X-axis, marking `prev_cutoff`.
  - Right panel: `(year, dist_id)` on `scale` X-axis, marking `pred` (PM forecast) and `cutoff` (Actual).
  - Horizontal dashed reference line at `y = p_prev` spanning across both panels.
- Standard explanation template:
  - `"In {t-1}, the cutoff {prev_cutoff:.2f} was in the **top {p_prev*100:.2f}%** of {prev_combo} candidates. In {t}, the top {p_prev*100:.2f}% starts at {pred:.2f} → PM forecasts {pred:.2f}. Actual cutoff: {cutoff:.2f}."`
- Special-case explanations (applied when true, without distorting the figure):
  - `status == "ok_combo_switch"`: explicitly state last year used combination `{prev_combo}`.
  - `p_actual_clamped == 1`: explain actual cutoff exceeds the distribution max (likely priority points) so it cannot be placed on the curve (omit actual cutoff marker on curve if out-of-range).
  - `clamped == 1`: explain forecast hit the percentile table boundary.
  - `flag_composite == 1`: explain cutoff is a composite admission score, not an exam score only.
- Curve-consistency check: compare `pred` against interpolated curve score at `p_prev` from `percentile_tables.parquet`; if difference exceeds tolerance (`> 0.02`), show a warning banner without modifying the chart data.
- Missing `(year, dist_id)` or `(prev_year, prev_dist_id)` shows an informative error naming the missing key without crashing.

## Testing Strategy
- Unit tests in `tests/app/test_row_warnings.py` covering all 6 spec test cases:
  1. Composite `HCMUS`/`SPKT` 2026 (`flag_composite=1`)
  2. `p_actual_clamped=1` (`HCMUE`/`HNUE` C00 2026)
  3. `formula_change=1` (`ULIS` 2025, `OU` 2026)
  4. `ok_combo_switch` (`SPKT` 2025 C01)
  5. `clamped=1` (`HCMUS_7480101_TT` 2025 B08)
  6. Multi-warning simultaneous row
- Unit tests in `tests/app/test_tab1_logic.py` covering:
  - Cascading filter retention & reset behavior
  - Unrounded `abs_err_30` comparison including ties & all-missing rows
- Unit tests in `tests/app/test_tab1_charts.py` covering:
  - F3 missing-year gap preservation (`None` in series, `connectgaps=False`)
  - F4 top-share label (`0.05 -> 5%`), distribution errors, curve deviation, and all 4 special-case narratives

## Boundaries
- **Always:** Compare `abs_err_30` unrounded before rounding for display; keep native scales on each F4 panel.
- **Ask first:** Changing the F4 curve-deviation warning threshold (`0.02`) or stacking F4 vertically by default on desktop.
- **Never:** Hard-code university/program IDs in `row_warnings.py` or `tab1.py`; compute percentiles or convert 30↔40 scales in UI code; connect lines over missing years.

## Success Criteria
1. App opens directly to a valid main 2024–2026 row with all 5 methods populated.
2. All 6 F5 test cases render exact expected warnings with zero crashes when multiple warnings apply.
3. F2 highlights ties accurately on unrounded `abs_err_30` and shows `N/A` + reason in 2023/non-main 2023–2024.
4. F3 shows 2021–2026 without bridging missing years, displays multi-field tooltips, and surfaces the scale/formula caveat + `source_url`.
5. F4 renders two independent-scale panels linked by `p_prev`, uses top-share `%`, and handles all 4 special cases cleanly.

## Out of Scope (Deferred)
- User-entered personal exam scores or admission probability simulation.
- Exporting chart images/CSVs from Tab 1.

## Open Questions
1. What are the exact column names of `percentile_tables.parquet` (specifically the score column name and `p_upper` column name)?
2. For F4, what deviation tolerance counts as *"off the curve by more than rounding"* (propose `0.02` points on native scale)?
3. On mobile viewports, should F4 panels stack vertically or remain scrollable horizontally? (Streamlit renders `plotly_chart` side-by-side subplots in one SVG/canvas, which shrinks on phones unless we either switch to vertical 2-row subplots via a mobile/compact toggle or allow two stacked `plotly_chart`s with matching `y`-range.)
