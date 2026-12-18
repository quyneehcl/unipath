# UniPath Vietnam — Step 8 web app

Streamlit app that presents the 2023–2026 **backtest** results (not a 2027 forecast).

## Run locally (from the repo root)

```bash
pip install -r app/requirements.txt
python src/export_app.py          # needs a clean git tree; writes data/app/
streamlit run app/webapp.py
```

`python src/export_app.py --allow-dirty` works while developing, but the footer then says the
data came from an uncommitted tree. Never deploy a dirty export.

Run the frontend unit and contract tests (no Streamlit server required):

```bash
pytest tests/app/ -v
```

## Streamlit Community Cloud deployment

- **Repository:** `quyneehcl/unipath` (branch `main`)
- **Main file path:** `app/webapp.py`
- **Dependencies:** `app/requirements.txt` (pinned `streamlit`, `pandas`, `pyarrow`, `plotly`; Streamlit Community Cloud automatically uses `app/requirements.txt` when the main file is inside `app/` — do not use the root `requirements.txt` for cloud deployment).

## Files

| File | Role |
|---|---|
| `../src/export_app.py` | Export layer: reads `data/processed/` + `reports/`, writes `data/app/`, asserts the data contract (2.2) |
| `ui_constants.py` | Shared method order, accessible palette/styles, and verbatim V5 copy constants |
| `data_loader.py` | Cached loading (`LoadResult` + `try_load`), schema/key checks, query helpers for F1–F4, F6, F7 |
| `row_warnings.py` | F5 warnings, built only from data columns |
| `webapp.py` | App shell: page config, header + disclaimer, 2 tabs (`By program`, `Overall results`), metadata footer |
| `charts.py` | F3, F4, F6, F7 Plotly builders (frontend) |

`row_warnings.py` is deliberately **not** called `warnings.py`: Streamlit puts `app/` on
`sys.path`, and that name would shadow Python's standard `warnings` module.

## Rules for the frontend

- **Read-only.** Never import from `src/`. Never recompute forecasts, MAE, within ±0.5, MAE_p,
  CIs, percentiles, PM interpolation or scale conversions. Filter, join, reshape, format only.
- Get data through `data_loader.load_metadata()`, `load_forecasts()`, `load_cutoffs()`,
  `load_percentile_tables()`, `load_results()`, `load_rq2_bundle()`, `load_rq3_bundle()`
  (returning `LoadResult`) or `load(name)` / `try_load(name)`. Errors name the file and problem:
  show them and stop **that feature only**, never show placeholder numbers.
- Footer: reads `commit` and `exported_at` from `data_loader.load_metadata()` (or `footer_text()`).

## Helper map

| Feature | Helpers |
|---|---|
| F1 filters | `universities`, `programs`, `combos` (main first, "(non-main)" labels), `years`, `keep_or_first`, `default_selection` |
| F2 table | `row_forecasts`, `forecast_table` → `available`, `na_reason`, `is_best` (unrounded, ties included) |
| F3 history | `actual_history` (resolves `per_combo` vs `shared` cutoff rows), `forecast_history`, `needs_scale_note` |
| F4 PM | `pm_panels` → row, `prev_curve`, `curve`, `pred_on_curve` (False → show the off-curve warning) |
| F5 warnings | `row_warnings.build_warnings(row_forecasts(...))` |
| F6 results | `results_view` (every filter explicit), `point_table` (n per metric, raises on unequal n), `diff_table`, `cluster_sensitivity`, `period_label` |
| F7 RQ2 | `rq2_mae_lines`, `rq2_mae_diff`, `rq2_slopes` (`interpretable` flag), `rq2_points` |

## Data notes

- `cutoffs`: `per_combo` rows store their own combination in `combo_main`; `shared` rows cover
  every combination in `combos`. Use `actual_history`, do not join on `program_id` alone.
- `results.csv` has period `2024-2024` (RQ3's "2023–2024" split): label it with `period_label`.
- `rq2_mae_by_year.csv`: CIs exist only for the `PM-B1` difference rows, not for the B1/PM lines.
- `p_upper` is the **top share**: p = 0.05 → "top 5%". Never show 1 − p.
