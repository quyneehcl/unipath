# UniPath Vietnam Streamlit Frontend Implementation Plan (V5)

> **For agentic workers:** REQUIRED SUB-SKILL: Use `subagent-driven-development` or `executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and verify the read-only Streamlit frontend (`app/`) for UniPath Vietnam Step 8 (V5 spec), preserving completed Tasks 1–2 while hardening schema verification, `AppTest` integration coverage, CI/privacy guards, and mobile UX, ready to merge cleanly into `quyneehcl/unipath`.

**Architecture:** Three decoupled frontend modules matching `spec/capability-map.md`: `app-shell-data` (data loading, schema/categorical guards, shell, constants), `tab1-program-explorer` (`F1–F5` per-program backtest & PM walkthrough), and `tab2-overall-results` (`F6–F8` RQ1/RQ2/RQ3 aggregate evaluation & about). Pure data/logic helpers stay free of `st.*` calls so `pytest` verifies every contract offline before Streamlit UI integration (`streamlit.testing.v1.AppTest`).

**Tech Stack:** Python 3.11+, Streamlit, Pandas, PyArrow, Plotly (pinned in `app/requirements.txt`), Pytest (dev only).

**Specs:**
- [spec/capability-map.md](../frontend-spec/capability-map.md)
- [spec/SPEC-app-shell-data.md](../frontend-spec/SPEC-app-shell-data.md)
- [spec/SPEC-tab1-program-explorer.md](../frontend-spec/SPEC-tab1-program-explorer.md)
- [spec/SPEC-tab2-overall-results.md](../frontend-spec/SPEC-tab2-overall-results.md)

## Global Constraints (V5)

- **Read-only boundary:** `app/` MUST NEVER `import` from `src/`, train models, recompute MAE/within ±0.5/MAE_p/CIs/percentiles/regressions, convert 30↔40 scales, or impute missing data.
- **Shadowing guard:** F5 module MUST be `app/row_warnings.py` (never `app/warnings.py`); invoke via `row_warnings.build_warnings(data_loader.row_forecasts(...))`.
- **Single source of truth & privacy:** Read only from `data/app/` resolved relative to `app/data_loader.py`; never read or commit `data/raw/` or `data/diemthi21-26raw/`; never hard-code metrics or commit hashes.
- **UI copy & conventions:** English UI (Vietnamese `university`/`program_name` preserved); exact top disclaimer `"These are 2023–2026 backtest results, not a forecast for the next admission year."`; scores to 2 decimals; shares as `%` (`p_upper` = top share, never `1 - p`); `err_30 = pred_30 - actual_30`; status/best never shown by color alone.
- **Minimal runtime deps:** `app/requirements.txt` contains only pinned `streamlit`, `pandas`, `pyarrow`, `plotly`.
- **Upstream protection:** Do NOT edit any Step 1–7 files in `quyneehcl/unipath` when merging `app/`.

## Review Focus (5 High-Risk Failure Modes)

1. **`warnings.py` shadowing stdlib `warnings`:** Verify `app/row_warnings.py` is imported as `row_warnings` when `app/` is on `sys.path` during `streamlit run app/webapp.py`.
2. **Unrounded tie comparison & missing forecasts (`F2`, `F3`):** Two methods with identical rounded 2-decimal errors (`0.454` vs `0.451`) must highlight only the true unrounded minimum, exact ties must highlight all tied methods, and missing years (Ridge/Hybrid 2023) must stay `None`/`N/A` with `connectgaps=False`.
3. **6-dimension filtering & per-metric RQ3 unequal-`n` blocker (`F6`):** Every `results.csv` query must filter all 6 dimensions (`analysis`, `test_set`, `subset`, `period`, `year`, `field`) + `ci_lo` nullness; unequal `n` across RQ3 methods **per metric** (including any method missing a row for a metric) must abort RQ3 rendering with an explicit error banner.
4. **F7.1 CI placement & F7.2 `rq2_slopes` gating:** `rq2_mae_lines` must draw point-only lines for `B1`/`PM` without inventing CIs; `rq2_mae_diff` plots CIs only on `method == "PM-B1"`; `rq2_slopes` sets `interpretable = True` solely for 2025 full-4-combo rows with `x_range >= 0.05`.
5. **Graceful degradation (`N7`) & privacy (`N1`):** Missing or column-corrupted files in `data/app/` must display exact file/column diagnostics for the affected widget without crashing the app, and `app/` must contain zero `src` imports or `data/raw` references.

---

## Dependency Graph & Build Phases

```text
Phase 1: app-shell-data [Tasks 1–2]  (Done)
   │
   ▼
Task 2.5: P0 Real-Data Schema Reconciliation Gate
   │
   ├───────────────────────────┐
   ▼                           ▼
Phase 2: tab1-program-explorer Phase 3: tab2-overall-results
  [Tasks 3–6: F1–F5 + AppTest]     [Tasks 7–9: F6–F8 + AppTest]
   │                           │
   └───────────┬───────────────┘
               ▼
Phase 4: CI, Golden Cases, Mobile Polish & Streamlit Cloud Deploy [Tasks 10–11]
```

---

## Phase 1: `app-shell-data` (P1 Foundation — Preserved)

### Task 1: Environment, Shared UI Constants & Synthetic Test Fixtures

**Files:**
- Create: `app/requirements.txt`
- Create: `app/ui_constants.py`
- Create: `tests/app/conftest.py`

**Interfaces:**
- Produces in `app/ui_constants.py`:
  - `DISCLAIMER_TEXT: str`
  - `METHOD_ORDER: tuple[str, ...] = ("B1", "B2", "PM", "Ridge", "Hybrid")`
  - `SERIES_COLORS: dict[str, str]` (`Actual`, `B1`, `B2`, `PM`, `Ridge`, `Hybrid`)
  - `SERIES_STYLES: dict[str, dict[str, str]]` (`dash`, `symbol` per series so encoding is never color-only)
  - `F2_FOOTNOTE: str`, `SCALE_FORMULA_NOTE: str`, `RIDGE_HYBRID_SENSITIVITY_NOTE: str`, `RQ1_RQ3_NO_COMPARE_NOTE: str`, `RQ2_2025_NOTE: str`, `RQ2_B00_NOTE: str`
- Produces in `tests/app/conftest.py`:
  - `sample_data_app(tmp_path)` fixture creating valid `forecasts.parquet`, `cutoffs.parquet`, `percentile_tables.parquet`, `results.csv`, `rq2_*.csv`, `rq3_*.csv`, `metadata.json` covering all 6 F5 test cases, RQ1/RQ3 rows, and F7.1/F7.2 cases.

- [x] **Step 1:** `app/requirements.txt` pins `streamlit`, `pandas`, `pyarrow`, and `plotly`; retain existing project pins.
- [x] **Step 2:** Write failing smoke test in `tests/app/test_ui_constants.py`.
- [x] **Step 3:** Run `pytest tests/app/test_ui_constants.py -v` → FAIL.
- [x] **Step 4:** Implement `app/ui_constants.py` and `tests/app/conftest.py`.
- [x] **Step 5:** Run `pytest tests/app/test_ui_constants.py -v` → PASS.
- [x] **Step 6:** Commit the constants, synthetic fixtures, and contract tests.

---

### Task 2: Read-Only Data Loader, Schema/Key Validator & App Shell (`app/data_loader.py`, `app/webapp.py`)

**Files:**
- Update: `app/data_loader.py`
- Create: `app/webapp.py`
- Update: `app/README.md`
- Test: `tests/app/test_data_loader.py`, `tests/app/test_webapp.py`

**Interfaces:**
- Consumes: `app/ui_constants.py`
- Produces in `app/data_loader.py`:
  - `LoadResult(data: pd.DataFrame | dict | None, error: str | None = None)`
  - `get_data_dir() -> Path` (resolved from `Path(__file__).resolve().parent.parent / "data" / "app"`)
  - `load_metadata() -> LoadResult`
  - `load_forecasts() -> LoadResult` (checks required columns + unique key `(method, year, program_id, combo)`)
  - `row_forecasts(forecasts_df: pd.DataFrame, *, year: int, program_id: str, combo: str) -> pd.DataFrame` (returns selected row's rows ordered by `METHOD_ORDER`)
  - `load_cutoffs() -> LoadResult`
  - `load_percentile_tables() -> LoadResult`
  - `load_results() -> LoadResult`
  - `load_rq2_bundle() -> dict[str, LoadResult]`
  - `load_rq3_bundle() -> dict[str, LoadResult]`

- [x] **Step 1:** Write failing tests in `tests/app/test_data_loader.py`.
- [x] **Step 2:** Run `pytest tests/app/test_data_loader.py -v` → FAIL.
- [x] **Step 3:** Implement `app/data_loader.py` (pure helpers with LRU caching keyed by export metadata and each file's modification time) and `app/webapp.py` Streamlit shell (page config, Header + `DISCLAIMER_TEXT`, 2 tabs `By program` & `Overall results`, Footer reading `commit` & `exported_at` from `load_metadata()`).
- [x] **Step 4:** Run `pytest tests/app/test_data_loader.py -v` → PASS.
- [x] **Step 5:** Update `app/README.md` (local run command & Streamlit Cloud entry path `app/webapp.py` + `app/requirements.txt` note).
- [x] **Step 6:** Commit `app/data_loader.py`, `app/webapp.py`, `app/README.md`, `tests/app/test_data_loader.py`.

### Checkpoint 1 (End of `app-shell-data`)
- [x] `python -m pytest tests/app/ -v` passes, including `tests/app/test_webapp.py` using `streamlit.testing.v1.AppTest`.
- [x] Open the web app from the repository root in PowerShell (do not use VS Code's **Run Code** button or run `python app\webapp.py`):
  ```powershell
  .\.venv\Scripts\python.exe -m pip install -r .\app\requirements.txt
  .\.venv\Scripts\python.exe -m streamlit run .\app\webapp.py
  ```
- [x] The app opens with or without `data/app/` exports; missing or invalid files show clear diagnostics without a traceback, and the disclaimer remains visible.
- [x] VS Code/Pylance uses `C:\unipath\.venv\Scripts\python.exe`, which has the pinned Streamlit dependency installed.

---

### Task 2.5 (P0 Gate): Real-Data Schema Reconciliation & Categorical Validation

> **Why here:** Moves real-schema inspection from Task 10 to immediately after Checkpoint 1 so Phases 2–3 (`tab1_logic`, `tab2_logic`, `charts`) and synthetic fixtures (`conftest.py`) match the exact `data/app/` files without rework.

**Reconciled Real `data/app/` Schemas (Verified against exported `data/app/`):**
- `forecasts.parquet` `(776, 34)`: includes `p_shift`, `formula_change_any`; `combo_offset` is nullable `str`; `status` ∈ `{"clamped", "fallback_main_prev", "ok", "ok_combo_switch"}`; `method` ∈ `{"B1", "B2", "Hybrid", "PM", "Ridge"}`.
- `cutoffs.parquet` `(247, 18)`: includes `field`, `formula`, `formula_change_any`, `flag_cert`, `combo_offset`, `note`.
- `percentile_tables.parquet` `(45151, 7)`: `['year', 'dist_id', 'score', 'n_ge', 'n_eq', 'p_upper', 'N']`.
- `results.csv` `(2816, 13)` & `rq3_summary.csv` `(70, 13)`: `analysis` ∈ `{'by_field', 'descriptive', 'main', 'robustness', 'sensitivity'}`; `subset` includes `'keep_ct2006'`; `metric` ∈ `{'MAE', 'MAE_p', 'bias', 'diff_MAE', 'within05'}`.
- `rq2_by_combo.csv` `(32, 9)`: includes `d_mean`, `d_top10`.
- `rq2_rows.csv` `(288, 23)`: includes `university`, `program_name`, `field`, `err_30`, `prev_dist_id`, `N_t`, `mean_t`, `top10_t`, `N_prev`, `mean_prev`, `top10_prev`, `dlogN`, `d_mean`, `d_top10`, `dist_id`.
- `rq2_mae_by_year.csv` `(12, 9)`, `rq2_regression.csv` `(10, 8)`, `rq2_combo_stats.csv` `(201, 7)`, `rq3_coef_importance.csv` `(11, 2)`.

**Files:**
- Modify: `app/data_loader.py` (reconcile `SCHEMAS`, add per-file `mtime_ns` into cache key alongside `metadata.json` stamp, add non-blocking categorical checks)
- Modify: `tests/app/conftest.py` (align synthetic fixtures to exact reconciled columns and dtypes, including `combo_offset` as string/None)
- Modify: `tests/app/test_data_loader.py` (test per-file `mtime_ns` invalidation & non-blocking categorical warnings while keeping `p_actual_clamped == 1` valid)
- Update: `tests/app/test_ui_constants.py` (keep its exact synthetic-export schema contract aligned)

- [x] **Step 1:** Updated `SCHEMAS` to match the reconciled exports. Per-file `mtime_ns` was already part of `_load`'s cache key; its invalidation test passes.
- [x] **Step 2:** Added non-blocking `validate_categories` diagnostics for unknown forecast `method` and `status` values without modifying/rejecting rows. Valid `p_actual_clamped == 1` and percentile boundaries remain accepted.
- [x] **Step 3:** Aligned synthetic exports to the reconciled columns and nullable string `combo_offset`, and updated the exact schema contract test.
- [x] **Step 4:** Ran `pytest tests/app/ -v` → PASS (15 tests). Commit intentionally omitted per user instruction.

---

## Phase 2: `tab1-program-explorer` (`F1–F5`)

### Task 3: Column-Driven Warning Engine (`app/row_warnings.py` — F5)

**Files:**
- Verify/Update: `app/row_warnings.py` (already exists in repo; verify `RowWarning` / `combo_offset` string formatting)
- Create: `tests/app/test_row_warnings.py`
- Update: `app/frontend-spec/SPEC-tab1-program-explorer.md` (resolve the `flag_cert == 2` copy against observed real data)

**Interfaces:**
- Consumes: `data_loader.row_forecasts(...) -> pd.DataFrame`
- Produces in `app/row_warnings.py`:
  - `RowWarning(code: str, text: str)` (alias/match `WarningItem` contract cleanly)
  - `build_warnings(rows: pd.DataFrame) -> list[RowWarning]` (called as `row_warnings.build_warnings(data_loader.row_forecasts(...))`)

- [x] **Step 1:** Added comprehensive tests in `tests/app/test_row_warnings.py` covering all 8 rules and the 6 V5 test cases:
  - `flag_composite == 1` (e.g., HCMUS/SPKT 2026)
  - `p_actual_clamped == 1` (e.g., HCMUE/HNUE C00 2026, main vs non-main message)
  - `formula_change == 1` (e.g., ULIS 2025, OU 2026)
  - `status == "ok_combo_switch"` (e.g., SPKT 2025 C01) and `fallback_main_prev`
  - `clamped == 1` listing exact clamped method names (e.g., `HCMUS_7480101_TT` 2025 B08)
  - `is_main == 0` with `combo_offset` (string dtype), `flag_cert == 1`, `flag_cert == 2`, and simultaneous multi-warning combination
  - Verify importing `row_warnings` works when `app/` is prepended to `sys.path` and stdlib `warnings` remains unshadowed.
- [x] **Step 2:** Ran `pytest tests/app/test_row_warnings.py -v` → PASS (11 tests); existing implementation already satisfies the verified warning behavior.
- [x] **Step 3:** No production update was needed; commit intentionally omitted per user instruction.

---

### Task 4: Linked Filters (`F1`) & 5-Method Forecast Table Logic (`F2`)

**Files:**
- Create: `app/tab1_logic.py`
- Test: `tests/app/test_tab1_logic.py`

**Interfaces:**
- Consumes: `METHOD_ORDER`, `data_loader.row_forecasts`
- Produces in `app/tab1_logic.py`:
  - `pick_default_selection(forecasts_df: pd.DataFrame) -> tuple[str, str, str, int]` (returns default `(university, program_id, combo, year)` for an `is_main == 1` row in `2024–2026` with all 5 methods valid)
  - `get_filter_options(forecasts_df: pd.DataFrame, *, university: str | None, program_id: str | None, combo: str | None, year: int | None) -> dict` (cascades valid options, sorts `is_main == 1` combo first, tags non-main `" (non-main)"`, preserves valid prior choices, returns empty flag if 0 matches)
  - `find_best_methods(row_df: pd.DataFrame) -> set[str]` (unrounded `abs_err_30` minimum, returning all tied methods or empty set if none valid)
  - `format_forecast_table(row_df: pd.DataFrame, *, year: int) -> tuple[pd.DataFrame, set[str], int | None]` (5 rows in `METHOD_ORDER`, `N/A` + reason for Ridge/Hybrid 2023 and non-main 2023–2024, 2-decimal score formatting, original `scale`)

- [x] **Step 1:** Added tests for default selection, cascading filter preservation/reset, empty filter state, `" (non-main)"` labeling, unrounded tie-breaking (`0.451` vs `0.454` + exact tie), and `N/A` reasons.
- [x] **Step 2:** Ran `pytest tests/app/test_tab1_logic.py -v` → expected missing-module failure before implementation.
- [x] **Step 3:** Implemented `app/tab1_logic.py` with pure selection, filter, best-method, and formatted-table helpers.
- [x] **Step 4:** Ran `pytest tests/app/test_tab1_logic.py -v` → PASS (12 tests); Pylance diagnostics were empty and real-export selection produced a 5-method table.
- [x] **Step 5:** Commit intentionally omitted per user instruction.

---

### Task 5: Cutoff History (`F3`) & Percentile Mapping (`F4`) Plotly Builders (`app/charts.py`)

**Files:**
- Create: `app/charts.py`
- Modify: `app/tab1_logic.py` (add PM narrative & special-case helper `build_pm_explanation`)
- Test: `tests/app/test_tab1_charts.py`
- Update: `app/frontend-spec/SPEC-tab1-program-explorer.md` (place F3/F4 test responsibilities with the chart builders)

**Interfaces:**
- Consumes: `SERIES_COLORS`, `SERIES_STYLES`, `METHOD_ORDER`
- Produces in `app/charts.py`:
  - `build_cutoff_history_chart(cutoffs_df: pd.DataFrame, forecasts_df: pd.DataFrame, *, program_id: str, combo: str) -> tuple[go.Figure, bool]` (returns `(fig, needs_scale_formula_note)`; x-axis `2021–2026`, `connectgaps=False`, tooltip with year/method/original score/30-pt score/error)
  - `build_pm_mapping_chart(pm_row: pd.Series, percentile_df: pd.DataFrame, *, deviation_tol: float = 0.02) -> tuple[go.Figure | None, str | None, bool]` (returns `(fig, error_msg, off_curve_warning)`; 2 side-by-side panels each on native score scale, shared `p_upper` `"Top p%"` Y-axis, horizontal `p_prev` line spanning panels, markers for `prev_cutoff`, `pred`, and `cutoff` unless `p_actual_clamped == 1`)
- Produces in `app/tab1_logic.py`:
  - `build_pm_explanation(pm_row: pd.Series) -> dict[str, str | list[str]]` (standard template + 4 special-case overrides: `ok_combo_switch`, `p_actual_clamped == 1`, `clamped == 1`, `flag_composite == 1`)

- [x] **Step 1:** Added tests in `tests/app/test_tab1_charts.py` checking:
  - F3 traces have `connectgaps=False`, Ridge/Hybrid `2023` is `None`, `needs_scale_formula_note=True` when `scale==40` or `formula_change==1`.
  - F4 left/right panels keep native X-axes, Y-axis uses top-share `%` (`0.05` -> `5%`, never `95%`), `p_actual_clamped==1` omits out-of-range actual marker and triggers special explanation, missing `dist_id` returns error without raising, off-curve check triggers warning without altering curve data.
- [x] **Step 2:** Ran `pytest tests/app/test_tab1_charts.py -v` → expected missing-module failure before implementation.
- [x] **Step 3:** Implemented both chart builders and `build_pm_explanation`; F4 deviation uses interpolation at `p_prev` without modifying export data.
- [x] **Step 4:** Ran `pytest tests/app/test_tab1_charts.py -v` → PASS (12 tests); both builders also returned valid figures with real exports.
- [x] **Step 5:** Commit intentionally omitted per user instruction.

---

### Task 6: Tab 1 UI Integration & `AppTest` (`app/tab1.py` & `app/webapp.py`) — **MVP Milestone**

**Files:**
- Create: `app/tab1.py`
- Modify: `app/webapp.py` (wire `tab1.render_tab1(...)` into `"By program"` tab + `st.spinner` during parquet loading)
- Create: `tests/app/test_tab1_apptest.py` (`streamlit.testing.v1.AppTest` integration suite)

**Interfaces:**
- Consumes: `data_loader`, `tab1_logic`, `row_warnings`, `charts`, `ui_constants`
- Produces: `render_tab1(forecasts_res, cutoffs_res, percentile_res) -> None`

- [x] **Step 1:** Implemented `app/tab1.py` following V5 layout order: `F1 linked filters` → `F5 warning panel` → `F2 forecast table + best-row badge + footnote` → `F3 cutoff history + scale/formula note + source_url link` → `F4 Percentile Mapping + explanation + curve-deviation warning`.
  - **`st.session_state` wiring:** Store/read `"tab1_university"`, `"tab1_program_id"`, `"tab1_combo"`, `"tab1_year"` via `st.session_state`, updating state immediately after `get_filter_options` cascade so valid prior choices persist and invalid downstream choices reset cleanly.
  - **Empty & loading states:** Render `"No matching programs"` info banner when filters yield 0 rows; wrap initial file loads in `st.spinner("Loading backtest data...")`.
  - **Mobile UX:** Render F2 table with horizontal scroll (`st.dataframe(..., use_container_width=True)` or `.unipath-table-scroll { overflow-x: auto; }`) instead of squishing columns, and tune F4 chart height/margins for 375px screens.
- [x] **Step 2:** Wired `render_tab1` in `app/webapp.py`.
- [x] **Step 3:** Added `streamlit.testing.v1.AppTest` integration tests in `tests/app/test_tab1_apptest.py` on synthetic fixtures:
  - App runs without exception with full data, `DISCLAIMER_TEXT` appears at top, and `plotly_chart` elements are emitted.
  - Missing file / missing column renders exact file/column error without traceback.
  - Changing a `selectbox` in F1 updates child options validly without error.
  - *(Documented scope limit: `AppTest` verifies the Streamlit element tree, interactions, and presence of `plotly_chart`; Plotly trace/axis/gap correctness remains verified by `tests/app/test_tab1_charts.py` on `go.Figure`.)*
- [x] **Step 4:** Ran `pytest tests/app/ -v` → PASS (55 tests). Verified the real-data app in browser at 1440px and 375px with no horizontal document overflow; local root and Streamlit health endpoints returned HTTP 200.
- [x] **Step 5:** Commit intentionally omitted per user instruction.

### Checkpoint 2 (MVP / Tab 1 Complete)
- [x] All unit + `AppTest` Tab 1 tests in `tests/app/` pass.
- [x] Tab 1 satisfies AC2 items for F1–F5 and N7 error resilience.

---

## Phase 3: `tab2-overall-results` (`F6–F8`)

### Task 7: RQ1/RQ3 Summary, Per-Metric Equal-`n` Blocker & Forest Plot (`app/tab2_logic.py`, `app/charts.py` — F6)

**Files:**
- Create: `app/tab2_logic.py`
- Modify: `app/charts.py` (add `build_forest_plot`)
- Test: `tests/app/test_tab2_logic.py`

**Interfaces:**
- Produces in `app/tab2_logic.py`:
  - `filter_results(results_df: pd.DataFrame, *, analysis: str, test_set: str, subset: str, period: str, year: str | int = "all", field: str = "all") -> pd.DataFrame`
  - `check_rq3_equal_n(rq3_df: pd.DataFrame, *, methods: tuple[str, ...] = METHOD_ORDER) -> str | None` (checks `n` **per metric** across all 5 methods; if any method has a differing `n` OR is missing a row for that metric, returns explicit blocker message to abort RQ3 rendering, else `None`)
  - `build_eval_table(df: pd.DataFrame, *, methods: tuple[str, ...]) -> pd.DataFrame` (formats `MAE`, `within05` as `%`, `MAE_p`, `bias` with separate `n` per metric)
  - `extract_diff_ci(df: pd.DataFrame) -> pd.DataFrame` (rows with `ci_lo` present for main `program_id` cluster vs `cluster_university` sensitivity)
- Produces in `app/charts.py`:
  - `build_forest_plot(main_ci_df: pd.DataFrame, sens_ci_df: pd.DataFrame | None = None) -> go.Figure` (plots `diff_MAE` + `[ci_lo, ci_hi]` + `0` line + `significant == 1` marker shape & color)

- [x] **Step 1:** Added `tests/app/test_tab2_logic.py` coverage for 6-dimension filtering, per-metric RQ3 equal-`n` checks (unequal counts and missing method rows), metric-specific `n`, `within05` percentage formatting, CI extraction, and forest-plot traces.
- [x] **Step 2:** Ran `pytest tests/app/test_tab2_logic.py -v` before implementation → expected missing-module collection failure.
- [x] **Step 3:** Implemented F6 filtering, RQ3 blocker, evaluation-table formatting, CI extraction, and the two-panel forest plot.
- [x] **Step 4:** Ran `pytest tests/app/test_tab2_logic.py -v` → PASS (7 tests). Real exports yielded RQ1 `MAE` values 0.875/0.833/0.814, RQ3 values 0.925/0.898/0.852/0.965/0.841, and no unequal-`n` blocker.
- [x] **Step 5:** Commit intentionally omitted per user instruction.

---

### Task 8: RQ2 Charts & Helpers (`rq2_mae_lines`, `rq2_mae_diff`, `rq2_slopes` — F7)

**Files:**
- Modify: `app/tab2_logic.py` (add `rq2_mae_lines`, `rq2_mae_diff`, `rq2_slopes`)
- Modify: `app/charts.py` (add `build_rq2_mae_chart`, `build_rq2_combo_scatter`, `build_rq2_combo_stats_chart`)
- Modify: `tests/app/test_tab2_logic.py`

**Interfaces:**
- Produces in `app/tab2_logic.py`:
  - `rq2_mae_lines(rq2_mae_df: pd.DataFrame, results_df: pd.DataFrame | None = None, *, include_ml: bool = False) -> pd.DataFrame` (point values only for `B1`/`PM` 2023–2026; optional `Ridge`/`Hybrid` 2024–2026 from `results.csv`)
  - `rq2_mae_diff(rq2_mae_df: pd.DataFrame) -> pd.DataFrame` (filters `method == "PM-B1"` with `ci_lo`, `ci_hi`)
  - `rq2_slopes(rq2_reg_df: pd.DataFrame) -> pd.DataFrame` (adds boolean `interpretable`: `True` ONLY when `year == 2025`, `sample == "all"` full 4-combo sample, and `x_range >= 0.05`)
- Produces in `app/charts.py`:
  - `build_rq2_mae_chart(lines_df: pd.DataFrame, diff_df: pd.DataFrame) -> go.Figure` (2-row subplot: top point-only MAE lines, bottom `PM − B1` diff with bootstrap CI error bars + zero reference line)
  - `build_rq2_combo_scatter(combo_df: pd.DataFrame, slopes_df: pd.DataFrame, rows_df: pd.DataFrame | None = None, *, show_rows: bool = False) -> go.Figure` (1 panel per year, point size = `n`, regression lines from `rq2_regression.csv`, interpretable vs descriptive styling, optional faded `rq2_rows.csv` overlay)
  - `build_rq2_combo_stats_chart(stats_df: pd.DataFrame) -> go.Figure`

- [x] **Step 1:** Added failing-first tests in `tests/app/test_tab2_logic.py` verifying:
  - `rq2_mae_lines` never fabricates CIs for `B1`/`PM`.
  - `rq2_mae_diff` selects only `method == "PM-B1"` rows with CIs.
  - `rq2_slopes` marks `interpretable=True` solely for 2025 full-sample rows with `x_range >= 0.05` (and `False` for B00-dropped 2025 or `x_range < 0.05`).
- [x] **Step 2:** Ran `pytest tests/app/test_tab2_logic.py -v` before implementation → expected missing-helper failures.
- [x] **Step 3:** Implemented the RQ2 selectors and all three Plotly builders using exported values and slopes.
- [x] **Step 4:** Ran `pytest tests/app/test_tab2_logic.py -v` → PASS (13 tests), then `pytest tests/app/ -v` → PASS (68 tests). Smoke-tested the RQ2 charts against the real `data/app/` exports.
- [x] **Step 5:** Commit intentionally omitted per user instruction.

---

### Task 9: About + Glossary (`F8`), Tab 2 UI Integration & `AppTest` (`app/tab2.py`, `app/about_content.py`, `app/webapp.py`)

**Files:**
- Create: `app/about_content.py`
- Create: `app/tab2.py`
- Modify: `app/webapp.py` (wire `tab2.render_tab2(...)` into `"Overall results"` tab)
- Create: `tests/app/test_tab2_apptest.py` (`streamlit.testing.v1.AppTest` integration suite)

**Interfaces:**
- Produces: `render_tab2(results_res, rq2_bundle, rq3_bundle) -> None`

- [x] **Step 1:** Drafted `app/about_content.py` with the project goal, 3 RQs, 5-method overview, scope/limitations, verbatim notebook `7a/7b/7c` conclusions, and static glossary.
- [x] **Step 2:** Implemented `app/tab2.py`:
  - `F6`: RQ1 / RQ3 sub-views (respecting per-metric RQ3 equal-`n` blocker), fixed non-comparison note, side-by-side `program_id` vs `cluster_university` sensitivity + fixed Ridge − Hybrid note, collapsible `st.expander` blocks for robustness (`drop_flag_cert2`, `drop_composite2026`), descriptive (`flag_cert0/1/2`, `formula_change1`), `by_field` (`"Descriptive only"`), and RQ3 `rq3_summary` / `rq3_coef_importance`.
  - `F7`: `F7.1` two-panel chart, `F7.2` combo scatter + `rq2_rows.csv` checkbox + verbatim 2025 & B00 notes, collapsible `F7.3` combo stats.
  - `F8`: About + Glossary section.
  - **Empty, loading & mobile states:** `st.spinner` when loading, explicit empty states if a filtered view has 0 rows, horizontal scroll tables, and tuned chart height/margins for F7.2 on 375px screens.
- [x] **Step 3:** Wired `render_tab2` in `app/webapp.py`.
- [x] **Step 4:** Added `streamlit.testing.v1.AppTest` integration tests in `tests/app/test_tab2_apptest.py`:
  - Full synthetic data runs cleanly with `DISCLAIMER_TEXT` and `plotly_chart` outputs.
  - Missing `results.csv` / `rq2_*.csv` or missing columns render named error banners without traceback.
  - Unequal-`n` in RQ3 renders the RQ3 blocker error without crashing RQ1 or F7.
- [x] **Step 5:** Ran `python -m pytest tests/app/ -v` → PASS (82 tests); committed the frontend implementation on `feat/streamlit-frontend`.

### Checkpoint 3 (All Features F1–F8 Complete)
- [x] Full `pytest tests/app/ -v` passes (unit + Tab 1/Tab 2 `AppTest` integration).
- [x] Both tabs work end-to-end on synthetic fixtures with zero `src` imports.

---

## Phase 4: CI, Golden Cases, Integration with `quyneehcl/unipath` & Deployment

### Task 10: CI Workflow, Raw-Data Guard, Golden Cases & Real-Data Acceptance Checks (AC1–AC4)

**Files (in `quyneehcl/unipath`):**
- Create: `.github/workflows/frontend-ci.yml`
- Verify: `.gitignore` excludes `data/raw/` and `data/diemthi21-26raw/` (already present; optionally add pre-commit hook check)
- Add/Update: `app/*`, `tests/app/*` (and `data/app/*` generated by clean `python src/export_app.py`)
- Do NOT modify: any Step 1–7 file (`src/evaluate.py`, `src/*.py`, `notebooks/*`, `reports/*`)

- [ ] **Step 1:** Sync with `main` remains pending: `origin/main` has one newer commit limited to `README.md`, `notebooks/7a_rq1.ipynb`, `reports/`, and `src/rq1.py`; it was not merged to keep this change within the frontend scope. Previously verified `python src/evaluate.py --check` (`check: all evaluation checks passed`) and confirmed the documented `err_30 = pred_30 - actual_30` sign convention matches `src/export_app.py`.
- [x] **Step 2:** Created `.github/workflows/frontend-ci.yml` for PR/push:
  - `pytest tests/app/ -v`
  - Static boundary check confirming 0 `from src` / `import src` matches in `app/`
  - Privacy check confirming `git ls-files` contains zero `data/raw/` or `data/diemthi21-26raw/` files.
- [x] **Step 3:** Populated exact F8 conclusion copy in `app/about_content.py` from notebooks `7a/7b/7c` at the exported commit.
- [x] **Step 4:** Ran `python -m pytest tests/app/ -v` and verified **5 fixed Golden Test Cases** against `data/processed/*.csv` + RQ1/RQ3 headlines against `reports/results.csv`:
  1. Normal `is_main == 1` row with all 5 methods (`2024–2026`)
  2. Missing-forecast row (`Ridge`/`Hybrid` in `2023`)
  3. Simultaneous multi-warning row
  4. `p_actual_clamped == 1` row (`HCMUE`/`HNUE` `C00` `2026`)
  5. Non-main combo (`is_main == 0`) row
- [x] **Step 5:** Ran the real-data app and inspected desktop (1440px) and mobile (375px); no horizontal document overflow, no browser console errors, and F5 scenarios are covered by the AppTest/unit suite.

---

### Task 11: Pull Request Merge & Streamlit Community Cloud Deployment (AC5)

- [ ] **Step 1:** Commit clean `app/`, `tests/app/`, and `.github/workflows/frontend-ci.yml` on feature branch (`git status` clean, zero untracked raw files).
- [ ] **Step 2:** Push branch and open PR into `quyneehcl/unipath` `main`; verify CI passes, complete team review, and merge without touching Steps 1–7.
- [ ] **Step 3:** On Streamlit Community Cloud (with confirmed GitHub access to `quyneehcl/unipath`), deploy `main` branch with main file path `app/webapp.py` (uses `app/requirements.txt` automatically).
- [ ] **Step 4:** Verify public URL loads in a private/incognito browser window and on a mobile phone without login, showing `DISCLAIMER_TEXT` and `metadata.json` commit hash in the footer.

---

## Out-of-Scope Backlog (Post-V5 — Do Not Build in F1–F8)

The following items are intentionally outside V5 scope and require explicit spec confirmation before future implementation:
- `Download Current View` (if ever approved, must export precomputed `data/app/` slices only)
- `Copy Results`
- `Method Comparison`
- `Chart Expand`
- `Reset Filters` (already covered by default selection + cascade keeping valid choices)

---

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Real `data/app/*.csv` or `parquet` schemas differ from earlier spec assumptions | High | **Mitigated early in Task 2.5** by reconciling exact columns/dtypes (`combo_offset: str`, `rq2_by_combo` 9 cols, `rq2_rows` 23 cols) before Phase 2 |
| `warnings.py` filename shadows Python stdlib `warnings` | High | Enforce `app/row_warnings.py` and test import under Streamlit-style `sys.path` |
| `AppTest` checks element tree but not Plotly visual rendering | Medium | Keep `go.Figure` trace/axis/gap assertions strict in `tests/app/test_tab1_charts.py` & `test_tab2_logic.py`, plus live browser check in Tasks 6 & 10 |
| Side-by-side Plotly subplots (`F4`, `F7.2`) or F2 table squish on mobile screens | Medium | Horizontal scroll wrapper for F2 table; tune margins, font sizes, legend orientation (`orientation="h"`), and compact heights during mobile check |
| Private repo GitHub permissions block Streamlit Cloud deploy | Medium | Confirm deploy account access upfront (N5); report deployment as blocked if access is pending |

## Resolved Open Questions (From Real `data/app/` Inspection)
1. **Exact schemas in `data/app/`:** Inspected and locked in **Task 2.5** (`results.csv` 13 cols, `rq2_by_combo.csv` 9 cols, `rq2_rows.csv` 23 cols, `rq3_coef_importance.csv` 2 cols + `feature` index, `forecasts.parquet` 34 cols with `combo_offset: str`).
2. **Existing `app/` files in `quyneehcl/unipath`:** `app/data_loader.py`, `app/row_warnings.py`, `app/README.md`, `app/requirements.txt` (PR #36/#37) plus Task 1–2 files (`app/ui_constants.py`, `app/webapp.py`, `tests/app/*`) are already present and preserved.
3. **Remaining to verify in Task 10:** Exact wording of final conclusions in notebooks `7a`, `7b`, `7c` and whether repo URL sharing is allowed in `F8`.
