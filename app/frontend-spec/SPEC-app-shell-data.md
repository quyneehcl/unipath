# Spec: `app-shell-data` — App Shell, Read-Only Data Layer & Deployment Config — V5

## Assumptions
1. **Charting library:** `plotly` (pinned in `app/requirements.txt`) is selected over Altair because F3 (multi-field tooltips + legend toggle), F4 (side-by-side subplots linked by a shared `p_prev` line), and F6 (forest plot with asymmetric CIs) share one consistent interactive library.
2. **Streamlit execution root:** The app is run from the repo root via `streamlit run app/webapp.py`, while `app/data_loader.py` resolves `data/app/` relative to `Path(__file__).resolve().parent.parent / "data" / "app"` so working-directory differences never break path loading.
3. **Standalone testability:** Until `P0` (`src/export_app.py`) produces real `data/app/` outputs in the `quyneehcl/unipath` repository, frontend unit/integration tests run against deterministic synthetic fixtures matching the V4 data contract.

## Objective
Provide the read-only foundation, visual shell, and deployment packaging for the public UniPath Vietnam Streamlit web app so that:
- Anyone can open the app in a desktop or mobile browser without login or local setup.
- All data reads are strictly cached, schema-validated, and isolated to `data/app/` (never importing `src/`, never touching `data/raw/` or `data/diemthi21-26raw/`).
- Missing or malformed files degrade gracefully per feature (clear error showing the file/column name, never crashing the whole page or fabricating numbers).
- The page immediately communicates scope and provenance via the required top disclaimer and metadata footer.

## Tech Stack
- **Language:** Python 3.11+
- **Dependencies (`app/requirements.txt` — pinned exact versions at implementation):**
  - `streamlit`
  - `pandas`
  - `pyarrow`
  - `plotly`
- **Dev/Test only (not in `app/requirements.txt`):** `pytest`

## Commands
```powershell
# Run app locally from repo root
streamlit run app/webapp.py

# Run frontend unit & contract tests
pytest tests/app/ -v

# Check read-only boundary (must return 0 matches)
rg -n "from src|import src" app/
```

## Project Structure
```text
app/
├── webapp.py            # Page config, header, required disclaimer, 3-tab shell, footer
├── data_loader.py       # LRU-cached loaders, schema/metadata validation, LoadResult
├── ui_constants.py      # Fixed method order, colors, line/marker styles, copy constants
├── requirements.txt     # Minimal pinned runtime deps (streamlit, pandas, pyarrow, plotly)
└── README.md            # Local run & Streamlit Community Cloud deploy notes
tests/
└── app/
    ├── conftest.py      # Synthetic data/app/ fixture builder matching V4 schema
    └── test_data_loader.py
```

## Code Style
- Type-annotated public functions returning explicit dataclasses/containers (`LoadResult`) rather than raising uncaught exceptions to Streamlit UI.
- Pure data loading and validation stay free of `st.*` rendering calls so `pytest` can test them without a running Streamlit server. File reads use LRU caching keyed by the export metadata and individual file modification times.

```python
from dataclasses import dataclass
from pathlib import Path
import pandas as pd

@dataclass(frozen=True)
class LoadResult:
    data: pd.DataFrame | dict | None
    error: str | None = None

def validate_columns(df: pd.DataFrame, required: tuple[str, ...], filename: str) -> str | None:
    missing = [col for col in required if col not in df.columns]
    if missing:
        return f"Missing required column(s) in {filename}: {', '.join(missing)}"
    return None
```

## Interface Contract (Provided to `tab1-program-explorer` and `tab2-overall-results`)
- `app/data_loader.py` exposes:
  - `get_data_dir() -> Path`
  - `load_metadata() -> LoadResult` (`commit`, `exported_at`, `n_rows`, `pipeline_check`)
  - `load_forecasts() -> LoadResult` (validates key `(method, year, program_id, combo)` and required V5 columns including `abs_err_30`, `within05`, `flag_composite`)
  - `row_forecasts(forecasts_df: pd.DataFrame, *, year: int, program_id: str, combo: str) -> pd.DataFrame` (returns the 5-method slice for one `(year, program_id, combo)` key in `METHOD_ORDER` for `F2` & `row_warnings.build_warnings`)
  - `load_cutoffs() -> LoadResult` (validates `year`, `program_id`, `combo`, `cutoff_30`, `scale`, `source_url`)
  - `load_percentile_tables() -> LoadResult` (validates `year`, `dist_id`, `score`, `p_upper`)
  - `load_results() -> LoadResult`
  - `load_rq2_bundle() -> dict[str, LoadResult]` (`mae_by_year`, `by_combo`, `regression`, `rows`, `combo_stats`)
  - `load_rq3_bundle() -> dict[str, LoadResult]` (`summary`, `coef_importance`)
- `app/ui_constants.py` exposes:
  - `DISCLAIMER_TEXT = "These are 2023–2026 backtest results, not a forecast for the next admission year."`
  - `METHOD_ORDER = ("B1", "B2", "PM", "Ridge", "Hybrid")`
  - `SERIES_COLORS` and `SERIES_STYLES` (color + dash/symbol encoding for `Actual` and all 5 methods so status/series is never conveyed by color alone).

## Testing Strategy
- **Framework:** `pytest`
- **Unit & contract tests (`tests/app/test_data_loader.py`):**
  - Missing file returns `LoadResult(data=None, error=...)` naming the missing filename without raising.
  - Missing required column returns `error` naming the file and exact missing column(s).
  - Duplicate `(method, year, program_id, combo)` key in `forecasts.parquet` is flagged cleanly.
  - Static check verifying zero `src` imports in `app/`.
- **Manual/UI checks:**
  - `streamlit run app/webapp.py` renders Header + Disclaimer + 3 Tabs + Footer (`commit`, `exported_at`) cleanly on desktop and mobile widths.

## Boundaries
- **Always:**
  - Keep UI text in English while preserving Vietnamese `university` and `program_name` values verbatim from data files.
  - Cache file reads by export metadata and individual file modification times; keep Streamlit rendering out of the data loader.
  - Resolve `data/app/` relative to `app/data_loader.py`.
- **Ask first:**
  - Adding any Python package outside `streamlit`, `pandas`, `pyarrow`, `plotly`.
  - Switching from Plotly to Altair.
- **Never:**
  - `import` anything from `src/`.
  - Read `data/raw/`, `data/diemthi21-26raw/`, or `reports/` directly at runtime.
  - Hard-code `commit` hashes, export timestamps, or fallback numeric metrics.
  - Use `app/requirements.txt` for Streamlit Cloud deployment.

## Success Criteria
1. Running `streamlit run app/webapp.py` shows title and exact disclaimer `"These are 2023–2026 backtest results, not a forecast for the next admission year."` above the tabs without scrolling.
2. Three top-level tabs exist: `"Program explorer"`, `"Overall results"`, and `"About"`.
3. Footer displays `commit` and `exported_at` read from `data/app/metadata.json` (or explicit missing-metadata warning if absent).
4. Removing or corrupting any single file in `data/app/` surfaces an error naming that file/column and leaves unaffected sections running.
5. `app/requirements.txt` contains only pinned `streamlit`, `pandas`, `pyarrow`, `plotly`, and `rg "src"` inside `app/` returns zero `src` imports.

## Out of Scope (Deferred)
- `src/export_app.py` implementation (upstream P0 task).
- Authentication, user accounts, database persistence, or external API calls.
- Any 2027 prediction or score-calculator feature.

## Open Questions
1. Does the team already have a preferred charting library between **Plotly** and **Altair**, or is Plotly approved?
2. Should `app/` live inside the existing private repo `quyneehcl/unipath` right away, or be developed first in `c:\streamlit` against synthetic fixtures until repo access / `data/app/` is available?
