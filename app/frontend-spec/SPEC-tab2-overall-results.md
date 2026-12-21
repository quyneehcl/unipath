# Spec: `tab2-overall-results` — Overall Results and RQ2 — V5

## Assumptions
1. **`results.csv` schema:** Assumed to have columns `analysis`, `test_set`, `subset`, `period`, `year`, `field`, `method`, `metric` (or wide metric columns `MAE`, `within05`, `MAE_p`, `bias`, `diff_MAE`), `n`, `estimate`/`value`, `ci_lo`, `ci_hi`, `significant`. Exact column names will be locked once a sample `reports/results.csv` is inspected.
2. **`rq2_*.csv` schemas:** Assumed `rq2_mae_by_year.csv` holds `year`, `method`, `mae`/`value`, `ci_lo`, `ci_hi`; `rq2_by_combo.csv` holds `year`, `combo`, `abs_dlog_n` (or equivalent `|Δlog N|` column), `mae`, `n`; `rq2_regression.csv` holds `year`, `slope`, `intercept`, `x_range`; `rq2_rows.csv` holds row-level points; `rq2_combo_stats.csv` holds `year`, `combo`, `n_candidates`/`N`, `mean_score`.
3. **F8 content source:** Notebook conclusions (`7a`, `7b`, `7c`) are not present in `c:\streamlit` yet; F8 will be drafted with strict placeholders tied to the V4 requirements and populated verbatim from `7a/7b/7c` before final sign-off.

## Objective
Present the aggregate empirical findings of the UniPath Vietnam study in the `Overall results` tab:
- **F6:** RQ1 and RQ3 evaluation tables (with exact per-metric `n` and `RQ3` equal-`n` blocker check), `diff_MAE` forest plots, `cluster_university` sensitivity comparison, and collapsible robustness/descriptive blocks.
- **F7:** RQ2 longitudinal error breakdown (`F7.1`), combination-level error vs `|Δlog N|` scatter with stored regression lines (`F7.2`), and optional 2021–2026 candidate volume/mean shift (`F7.3`).
- Project overview, notebook conclusions, and technical notes are in the separate `About` tab.

## Tech Stack & Dependencies
- Consumes `app-shell-data` (`load_results`, `load_rq2_bundle`, `load_rq3_bundle`, `SERIES_COLORS`, `SERIES_STYLES`).
- Libraries: `streamlit`, `pandas`, `plotly`.

## Commands
```powershell
# Run Tab 2 unit tests (results.csv filtering, RQ3 equal-n blocker, forest plot & RQ2 chart builders)
pytest tests/app/test_tab2_logic.py -v
```

## Project Structure
```text
app/
├── tab2.py              # Overall results and About tab layouts
├── charts.py            # Adds build_forest_plot (F6), build_rq2_mae_chart (F7.1), build_rq2_scatter (F7.2), build_rq2_combo_stats (F7.3)
└── about_content.py     # Structured About copy (synced to notebooks 7a/7b/7c)
tests/
└── app/
    └── test_tab2_logic.py
```

## Code Style
- Enforce strict pre-filtered query helpers over `results.csv` so no block ever accidentally mixes `analysis`, `test_set`, `subset`, `period`, `year`, and `field` rows.

```python
def filter_results(
    df: pd.DataFrame,
    *,
    analysis: str,
    test_set: str,
    subset: str,
    period: str,
    year: str | int = "all",
    field: str = "all",
) -> pd.DataFrame:
    mask = (
        (df["analysis"] == analysis)
        & (df["test_set"] == test_set)
        & (df["subset"] == subset)
        & (df["period"] == period)
        & (df["year"].astype(str) == str(year))
        & (df["field"].astype(str) == str(field))
    )
    return df.loc[mask].copy()
```

## Functional Specifications by Feature

### F6 — Evaluation Summary (`results.csv` & `rq3_*.csv`)
- **Filtering contract:** Every query filters explicitly on all 6 dimensions: `analysis`, `test_set`, `subset`, `period`, `year`, `field`.
  - Point estimates: rows where `ci_lo` is null/empty.
  - Confidence intervals: rows where `ci_lo` is non-null.
- **Two Views (`RQ1` and `RQ3`):**
  - `RQ1` (`test_set = "RQ1"`, periods `2023-2026`, `2023-2024`, `2025-2026`; methods `B1, B2, PM`).
  - `RQ3` (`test_set = "RQ3"`, period `2024-2026`; all 5 methods `B1, B2, PM, Ridge, Hybrid`).
  - **RQ3 Blocker Guard:** Verify all 5 methods in RQ3 share identical `n` for each metric (`108` for point metrics, `106` for `MAE_p`). If methods differ in `n`, abort rendering RQ3 and display a prominent error banner.
  - **Cross-view guard:** Display fixed UI note warning users never to compare raw MAE across RQ1 (`n=144`) and RQ3 (`n=108`).
- **Metric Table:** Displays `MAE`, `within05` (formatted as `%`), `MAE_p`, `bias`, with **explicit `n` per metric** (e.g., `MAE (n=144)`, `MAE_p (n=142)`).
- **Forest Plot & Sensitivity:**
  - Plot `diff_MAE` with `[ci_lo, ci_hi]` error bars and vertical `0` reference line; distinguish `significant == 1` using both marker shape/label and color (never color alone).
  - Display `cluster_university` sensitivity (`analysis = "sensitivity"`, `subset = "cluster_university"`) side-by-side with main `program_id`-cluster CI.
  - Fixed required note: Ridge − Hybrid is statistically significant when bootstrapping by program `[0.001, 0.233]` (`significant = 1`) but **not** significant when bootstrapping by university `[−0.050, 0.263]`.
- **Secondary Collapsible Blocks (`st.expander`):**
  - Robustness checks: `drop_flag_cert2`, `drop_composite2026`.
  - Descriptive subgroups: `flag_cert0`, `flag_cert1`, `flag_cert2`, `formula_change1`.
  - `by_field`: explicitly labeled `"Descriptive only"`.
  - Optional RQ3 feature-importance/summary sub-panel from `rq3_summary.csv` and `rq3_coef_importance.csv`.

### F7 — RQ2 Analysis (`rq2_*.csv`, `results.csv`)
- **F7.1 — MAE by Test Year (Two-Panel Layout, matching `rq2_mae_by_year.png` in 7b):**
  - **Top panel (helper `rq2_mae_lines`):** `B1` and `PM` MAE lines for `2023–2026`, **point values only** (the export contains no CI for these lines). Optionally overlay `Ridge` and `Hybrid` `2024–2026` from `results.csv` (never bridging 2023).
  - **Bottom panel (helper `rq2_mae_diff`):** `PM − B1` MAE difference per year **with its bootstrap CI**, filtered from `rq2_mae_by_year.csv` rows where `method == "PM-B1"`.
- **F7.2 — MAE vs `|Δlog N|` (Combination Level):**
  - Primary points from `rq2_by_combo.csv`: 1 point per combination (`A00, D01, B00, C00`), marker size scaled by `n` (number of programs), paneled by year (`2023, 2024, 2025, 2026`).
  - Regression line and `x_range` read directly from `rq2_regression.csv` via helper `rq2_slopes`, whose `interpretable` flag is `True` **only** for `2025`, full sample of all four combinations, and `x_range >= 0.05` (zero regression/correlation computed in app).
  - Optional toggle (`st.checkbox`, default off) to overlay faded row-level points from `rq2_rows.csv`.
  - Fixed UI notes:
    1. `"Only 2025 is interpreted; in other years x_range < 0.05, so the slope is unstable."`
    2. `"Dropping B00 flips the sign of PM's slope (0.98 → −1.67); B1's slope stays positive but grows from 0.46 to 4.24. Without B00 the remaining three combinations span only 0.19 in |ΔlogN|, so neither slope is stable. Slopes are descriptive only; only 2025 slopes on all four combinations are shown as interpretable."`
- **F7.3 — Combination Stats 2021–2026 (optional/collapsible):** Candidate volume `N` and mean score per combination from `rq2_combo_stats.csv` to illustrate the 2025 distribution break.

### About tab
- Structured overview in a separate third top-level tab:
  - Project goal & backtest scope (36 programs, 12 universities, 6 fields, 2023–2026).
  - Research Questions (RQ1, RQ2, RQ3).
  - 5-method summary (`B1`, `B2`, `PM`, `Ridge`, `Hybrid`).
  - Key limitations (no 2027 forecast, formula changes, certificate conversions/bonuses, 2026 composite scores, university clustering sensitivity).
  - Conclusions matching notebooks `7a/7b/7c` at the exported commit; repo link if permitted.
  - Technical notes use a readable line width of 65–75ch and identify notebook-only values not stored in `data/app/`.

## Testing Strategy
- Unit tests in `tests/app/test_tab2_logic.py`:
  - `filter_results` requires all 6 filter dimensions and separates point estimates (`ci_lo` null) from CIs (`ci_lo` present).
  - RQ3 equal-`n` blocker triggers when one method has `n=107` while others have `108`.
  - `within05` formats as `%`; `n` renders separately for `MAE` vs `MAE_p`.
  - RQ2 `rq2_mae_lines` returns point-only `B1`/`PM` lines without fabricating CIs; `rq2_mae_diff` selects `method == "PM-B1"` with CIs; `rq2_slopes` sets `interpretable = True` solely for 2025 full-4-combo rows with `x_range >= 0.05`.
  - RQ2 scatter uses `rq2_by_combo.csv` + `rq2_regression.csv` without computing any regression in Python.
- Mobile responsiveness check: verify expanders, tables, and faceted RQ2 charts remain readable at ~375px viewport width.

## Boundaries
- **Always:** Check equal `n` across methods in RQ3 before rendering; label `by_field` as `"Descriptive only"`; display the fixed Ridge − Hybrid and RQ2 2025 notes.
- **Ask first:** Changing RQ2 panel layout (e.g., 2×2 grid vs 1×4 row vs year tabs on mobile) or exposing `rq3_coef_importance.csv` chart format before seeing its exact columns.
- **Never:** Recompute bootstrap CIs, correlations, or weighted regressions in `app/`; pool RQ1 and RQ3 MAEs into one comparison chart.

## Success Criteria
1. F6 renders RQ1 and RQ3 tables with separate `n` per metric and passes AC1 check figures (`RQ1: PM 0.814 / B2 0.833 / B1 0.875`; `RQ3: Hybrid 0.841 / PM 0.852 / B2 0.898 / B1 0.925 / Ridge 0.965`) dynamically from `results.csv` without hard-coding.
2. F6 forest plot shows `program_id` vs `cluster_university` sensitivity side-by-side with the Ridge − Hybrid note.
3. RQ3 blocker prevents rendering if methods have unequal `n`.
4. F7.1 and F7.2 render strictly from `rq2_*.csv` with the 2025 `x_range` caveat and optional `rq2_rows.csv` overlay.
5. About contains no claims beyond notebooks `7a/7b/7c`, verifies exported headline numbers against `data/app/`, and renders cleanly on desktop and mobile.

## Out of Scope (Deferred)
- Interactive re-bootstrapping or custom subset selection beyond exported `results.csv` slices.
- Running live regression on user-filtered subsets in F7.

## Open Questions
1. Please share sample headers (first 5–10 rows) of `reports/results.csv`, `reports/rq2_*.csv`, and `reports/rq3_*.csv` so column names and exact `analysis`/`subset`/`period` values are verified before planning/coding F6 and F7.
2. Please share the final conclusion text (or excerpts) from notebooks `7a`, `7b`, and `7c` and whether the GitHub repo link can be publicly shown in **F8**.
