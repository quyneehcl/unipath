# UniPath Vietnam — Step 8 Streamlit app

Read-only app for the 2023–2026 admission cutoff **backtest** results (not a forecast for the
next admission year). It has four tabs (Overview, Explore a program, Results, Method & notes), with
data-load diagnostics and export provenance. The app is merged into `main` and tested by GitHub
CI (`.github/workflows/frontend-ci.yml`). See the
[frontend upgrade plan](frontend-tasks/upgrade-plan.md) for step status.

## Run locally

Requires Python 3.11 or later (`pandas==3.0.6`); CI uses Python 3.12. Run every command from
the repository root.

**macOS / Linux**

```bash
python3 -m pip install -r app/requirements.txt
python3 -m streamlit run app/webapp.py
```

**Windows (PowerShell)**, with the project virtual environment's interpreter (this does not
depend on which Python VS Code's **Run Code** button selects):

```powershell
.\.venv\Scripts\python.exe -m pip install -r .\app\requirements.txt
.\.venv\Scripts\python.exe -m streamlit run .\app\webapp.py
```

While editing the app, start it with `UNIPATH_DEV=1` in front of the command (macOS/Linux:
`UNIPATH_DEV=1 python3 -m streamlit run app/webapp.py`; PowerShell: `$env:UNIPATH_DEV=1` first)
so that every rerun re-imports the modules in `app/` instead of keeping the old ones in memory.

Open the URL printed by Streamlit (normally `http://localhost:8501`). The shell still opens when
`data/app/` files are missing; it displays the affected file diagnostics instead of terminating.
To regenerate the exports, run `python src/export_app.py` from a clean working tree.

Install the test-only dependency and run the frontend tests. `pytest.ini` at the repository root
puts the root on the import path, so a plain `pytest` also works.

**macOS / Linux**

```bash
python3 -m pip install pytest
python3 -m pytest tests/app -v
```

**Windows (PowerShell)**

```powershell
python -m pip install pytest
python -m pytest tests/app -v
```

## Streamlit Community Cloud

- **Live app:** <https://group6-dsprog.streamlit.app/>
- **Repository:** `quyneehcl/unipath`, branch `main`
- **Main file path:** `app/webapp.py`
- **Runtime dependencies:** `app/requirements.txt`
- **Python version:** choose 3.12 under *Advanced settings* (`pandas==3.0.6` needs 3.11 or later)

## Current modules

| File | Role |
|---|---|
| `webapp.py` | Streamlit shell, four tabs, loading diagnostics, disclaimer, and provenance footer |
| `overview.py` | Overview tab: research question, how percentile mapping works, and the main answers |
| `tab1.py` | Explore a program tab: page layout |
| `tab1_logic.py` | Filters and forecast-table logic for that tab, without Streamlit code |
| `tab2.py` | Results tab and Method & notes tab: page layout |
| `tab2_logic.py` | Evaluation tables, confidence intervals and RQ2 helpers, without Streamlit code |
| `about_content.py` | Fixed text: project overview, conclusions and glossary |
| `charts.py` | All Plotly charts |
| `data_loader.py` | Read-only loaders and schema/key validation for `data/app/` |
| `ui_constants.py` | Shared labels, formatting, tokens, chart styles, and required UI text |
| `row_warnings.py` | Column-driven heads-up messages for program rows |

`row_warnings.py` is deliberately not named `warnings.py`, so adding `app/` to `sys.path` cannot
shadow Python's standard-library `warnings` module.

The app must only read exported `data/app/` files. It must not import from `src/`, recompute
metrics, or read raw data. Missing or invalid exports are reported in the affected tab; the app
does not substitute placeholder results.
