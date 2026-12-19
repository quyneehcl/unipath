# Capability Map: UniPath Vietnam Streamlit Frontend (Step 8)

This map decomposes the `app/` frontend into three independently specifiable, testable, and deliverable modules aligned with V4 priorities (`P1` → `P3`) and strict read-only data boundaries (`data/app/` only, zero imports from `src/`).

| Module id | Responsibility | Priority | Depends on | Spec |
|---|---|---|---|---|
| `app-shell-data` | App shell (`app/app.py` frame, header/disclaimer, 2-tab layout, footer), cached loaders & schema/metadata validation (`app/data_loader.py`), shared UI constants, `app/requirements.txt`, `app/README.md`, synthetic test fixtures | P1 | — | [SPEC-app-shell-data.md](./SPEC-app-shell-data.md) |
| `tab1-program-explorer` | Tab 1 (`By program`): linked filters (`F1`), column-driven warning panel (`F5`, `app/row_warnings.py`), 5-method forecast table (`F2`), 2021–2026 cutoff history chart (`F3`), 2-panel Percentile Mapping chart & explanations (`F4`, `app/charts.py`) | P1 (`F1–F3, F5`), P2 (`F4`) | `app-shell-data` | [SPEC-tab1-program-explorer.md](./SPEC-tab1-program-explorer.md) |
| `tab2-overall-results` | Tab 2 (`Overall results`): RQ1/RQ3 evaluation summary, forest plot & university-cluster sensitivity (`F6`), RQ2 charts (`F7.1–F7.3`), About section (`F8`), mobile layout polish | P2 (`F6`), P3 (`F7, F8`) | `app-shell-data` | [SPEC-tab2-overall-results.md](./SPEC-tab2-overall-results.md) |

## Dependency Direction & Build Order

```text
app-shell-data
   ├──▶ tab1-program-explorer
   └──▶ tab2-overall-results
```

- **Build order:** `app-shell-data` → `tab1-program-explorer` and `tab2-overall-results` (the two tab modules are independent of each other and can be planned and implemented sequentially or in parallel once `app-shell-data` interfaces are frozen).
- **External upstream dependency (outside frontend scope):** `P0` (`src/export_app.py` generating `data/app/`). Frontend development and tests run against schema-matched synthetic fixtures in `tests/fixtures/` until `data/app/` is exported from the research repo.
