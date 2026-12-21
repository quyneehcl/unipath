# Frontend Task Checklist (`app/`) — UniPath Vietnam V5

Source plan: [plan.md](./plan.md)

> Historical foundation checklist: its unchecked tasks describe the original skeleton milestone and are not the current UI completion status. Track current work in the [frontend upgrade plan](./upgrade-plan.md); S00–S17 are complete locally, S19 visual acceptance is complete, and S18 awaits a GitHub run after push.

## Phase 1: `app-shell-data` (Preserved Foundation)
- [x] **Task 1:** Create `app/requirements.txt`, `app/ui_constants.py`, and `tests/app/conftest.py` (synthetic `data/app/` fixtures + V5 constants tests)
- [x] **Task 2:** Implement `app/data_loader.py` (`LoadResult`, `row_forecasts` & schema/key checks), `app/webapp.py` shell (Header, Disclaimer, 2 Tabs, Footer), and `app/README.md`

### Checkpoint 1: Foundation
- [x] `python -m pytest tests/app/ -v` passes, including the Streamlit `AppTest` smoke test
- [x] `streamlit run app/webapp.py` starts with valid or missing exports and reports data errors without crashing

## P0 Gate: Real-Data Schema Reconciliation
- [ ] **Task 2.5:** Reconcile `SCHEMAS`, per-file `mtime_ns` cache invalidation & non-blocking categorical checks in `app/data_loader.py` (`combo_offset: str`, `rq2_by_combo` 9 cols, `rq2_rows` 23 cols, `cutoffs` 18 cols), and align `tests/app/conftest.py`

## Phase 2: `tab1-program-explorer` (P1 MVP + P2 F4)
- [ ] **Task 3:** Verify `app/row_warnings.py` against all 8 F5 rules & complete `tests/app/test_row_warnings.py`
- [ ] **Task 4:** Implement `app/tab1_logic.py` (F1 linked filters + empty state + default 2024–2026 main row; F2 unrounded tie-aware highlight + `N/A` reasons) + `tests/app/test_tab1_logic.py`
- [ ] **Task 5:** Implement `app/charts.py` (`build_cutoff_history_chart` F3, `build_pm_mapping_chart` F4) and `build_pm_explanation` + `tests/app/test_tab1_charts.py`
- [ ] **Task 6:** Implement `app/tab1.py` (`st.session_state`, `st.spinner`, empty state, horizontal-scroll F2 table), wire into `app/webapp.py`, and add `AppTest` integration tests (`tests/app/test_tab1_apptest.py`)

### Checkpoint 2: Tab 1 (MVP)
- [ ] All unit + Tab 1 `AppTest` integration tests pass (`pytest tests/app/ -v`)
- [ ] Desktop + 375px mobile smoke test passes in Streamlit

## Phase 3: `tab2-overall-results` (P2 F6 + P3 F7/F8)
- [ ] **Task 7:** Implement F6 helpers in `app/tab2_logic.py` (6-dim `filter_results`, per-metric RQ3 equal-`n` blocker, per-metric `n`) and `build_forest_plot` in `app/charts.py` + `tests/app/test_tab2_logic.py`
- [ ] **Task 8:** Implement F7 helpers (`rq2_mae_lines`, `rq2_mae_diff`, `rq2_slopes`) and RQ2 charts (`build_rq2_mae_chart`, `build_rq2_combo_scatter`, `build_rq2_combo_stats_chart`) + tests
- [ ] **Task 9:** Implement `app/about_content.py` (F8 + static Glossary) and `app/tab2.py`, wire into `app/webapp.py`, and add `AppTest` integration tests (`tests/app/test_tab2_apptest.py`)

### Checkpoint 3: Feature Complete
- [ ] Full `pytest tests/app/ -v` passes (unit + Tab 1/Tab 2 `AppTest` integration)
- [ ] Zero `src` imports in `app/`

## Phase 4: CI, Golden Cases, Merge to `quyneehcl/unipath` & Deploy (AC1–AC5)
- [ ] **Task 10:** Add `.github/workflows/frontend-ci.yml` (pytest + zero `src` + zero raw-data check), verify `src/evaluate.py --check`, finalize F8 `7a/7b/7c` copy, verify 5 fixed Golden Test Cases & AC1–AC4 + 375px mobile polish
- [ ] **Task 11:** Push PR, merge cleanly into `main` without touching Steps 1–7, deploy to Streamlit Community Cloud (`app/webapp.py`), verify public incognito & phone access (AC5)
