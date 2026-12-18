# Frontend Task Checklist (`app/`) — UniPath Vietnam V5

Source plan: [tasks/plan.md](./plan.md)

## Phase 1: `app-shell-data` (P1 Foundation)
- [x] **Task 1:** Create `app/requirements.txt`, `app/ui_constants.py`, and `tests/app/conftest.py` (synthetic `data/app/` fixtures + V5 constants tests)
- [x] **Task 2:** Implement `app/data_loader.py` (`LoadResult`, `row_forecasts` & schema/key checks), `app/webapp.py` shell (Header, Disclaimer, 2 Tabs, Footer), and `app/README.md`

### Checkpoint 1: Foundation
- [x] `pytest tests/app/ -v` passes
- [x] `app/webapp.py` boots cleanly with missing-data resilience (verified via `tests/app/test_webapp.py`)

## Phase 2: `tab1-program-explorer` (P1 MVP + P2 F4)
- [ ] **Task 3:** Complete `tests/app/test_row_warnings.py` covering existing `app/row_warnings.py` (all 8 F5 rules, zero university hard-coding)
- [ ] **Task 4:** Implement `app/tab1_logic.py` (F1 linked filters + default 2024–2026 main row; F2 unrounded tie-aware highlight + `N/A` reasons) + `tests/app/test_tab1_logic.py`
- [ ] **Task 5:** Implement `app/charts.py` (`build_cutoff_history_chart` F3, `build_pm_mapping_chart` F4) and `build_pm_explanation` + `tests/app/test_tab1_charts.py`
- [ ] **Task 6:** Implement `app/tab1.py` and wire into `app/webapp.py`

### Checkpoint 2: Tab 1 (MVP)
- [ ] All Tab 1 unit tests pass (`pytest tests/app/ -v`)
- [ ] Desktop + 375px mobile smoke test passes in Streamlit

## Phase 3: `tab2-overall-results` (P2 F6 + P3 F7/F8)
- [ ] **Task 7:** Implement F6 helpers in `app/tab2_logic.py` (6-dim `filter_results`, RQ3 equal-`n` blocker, per-metric `n`) and `build_forest_plot` in `app/charts.py` + `tests/app/test_tab2_logic.py`
- [ ] **Task 8:** Implement F7 helpers (`rq2_mae_lines`, `rq2_mae_diff`, `rq2_slopes`) and RQ2 charts (`build_rq2_mae_chart`, `build_rq2_combo_scatter`, `build_rq2_combo_stats_chart`) + tests
- [ ] **Task 9:** Implement `app/about_content.py` (F8) and `app/tab2.py`, wire into `app/webapp.py`

### Checkpoint 3: Feature Complete
- [ ] Full `pytest tests/app/ -v` passes
- [ ] Zero `src` imports (`rg -n "from src|import src" app/`)

## Phase 4: Merge to `quyneehcl/unipath` & Deploy (AC1–AC5)
- [ ] **Task 10:** Sync `quyneehcl/unipath`, verify `src/evaluate.py --check` & `data/app/` schemas, finalize F8 notebook conclusions, verify AC1–AC4 + mobile polish
- [ ] **Task 11:** Push PR, merge cleanly into `main` without touching Steps 1–7, deploy to Streamlit Community Cloud, verify public incognito & phone access (AC5)
