# UniPath Vietnam — Step 8 Streamlit app

Read-only app for the 2023–2026 admission cutoff **backtest** results (not a forecast for the
next admission year). It includes a Program explorer, Overall results, and About tab, with
data-load diagnostics and export provenance. The UI implementation is complete locally; GitHub
CI and deployment remain pending because the changes have not been pushed. See the
[frontend upgrade plan](frontend-tasks/upgrade-plan.md) for step status.

## Run locally

From the repository root, run the app with the project virtual environment's interpreter (this
does not depend on which Python VS Code's **Run Code** button selects):

```powershell
.\.venv\Scripts\python.exe -m pip install -r .\app\requirements.txt
.\.venv\Scripts\python.exe -m streamlit run .\app\webapp.py
```

Open the URL printed by Streamlit (normally `http://localhost:8501`). The shell still opens when
`data/app/` files are missing; it displays the affected file diagnostics instead of terminating.
To regenerate the exports, run `python src/export_app.py` from a clean working tree.

Install the test-only dependency and run the frontend tests:

```powershell
python -m pip install pytest
python -m pytest tests/app/ -v
```

## Streamlit Community Cloud

- **Repository:** `quyneehcl/unipath`, branch `main`
- **Main file path:** `app/webapp.py`
- **Runtime dependencies:** `app/requirements.txt`

## Current modules

| File | Role |
|---|---|
| `webapp.py` | Streamlit shell, three tabs, loading diagnostics, disclaimer, and provenance footer |
| `data_loader.py` | Read-only loaders and schema/key validation for `data/app/` |
| `ui_constants.py` | Shared labels, formatting, tokens, chart styles, and required UI text |
| `row_warnings.py` | Column-driven heads-up messages for program rows |

`row_warnings.py` is deliberately not named `warnings.py`, so adding `app/` to `sys.path` cannot
shadow Python's standard-library `warnings` module.

The app must only read exported `data/app/` files. It must not import from `src/`, recompute
metrics, or read raw data. Missing or invalid exports are reported in the affected tab; the app
does not substitute placeholder results.
