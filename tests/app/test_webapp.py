from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path
import runpy
import sys
from types import ModuleType

from app import data_loader
from app.ui_constants import DISCLAIMER_TEXT


def _make_fake_streamlit() -> tuple[ModuleType, dict]:
    recorded: dict = {
        "page_config": None,
        "markdown": [],
        "tabs": [],
        "errors": [],
        "infos": [],
    }
    st = ModuleType("streamlit")
    st.cache_data = lambda *args, **kwargs: (lambda fn: fn)  # type: ignore[attr-defined]
    st.set_page_config = lambda **kwargs: recorded.__setitem__("page_config", kwargs)  # type: ignore[attr-defined]
    st.markdown = lambda text, **kwargs: recorded["markdown"].append(text)  # type: ignore[attr-defined]
    st.tabs = lambda labels: (recorded["tabs"].extend(labels) or [nullcontext() for _ in labels])  # type: ignore[attr-defined]
    st.error = lambda msg: recorded["errors"].append(msg)  # type: ignore[attr-defined]
    st.info = lambda msg: recorded["infos"].append(msg)  # type: ignore[attr-defined]
    return st, recorded


def test_webapp_renders_header_tabs_and_footer_with_valid_data(
    sample_data_app: Path, monkeypatch
) -> None:
    fake_st, recorded = _make_fake_streamlit()
    monkeypatch.setitem(sys.modules, "streamlit", fake_st)
    monkeypatch.setattr(data_loader, "get_data_dir", lambda: sample_data_app)

    sys.modules.pop("app.webapp", None)
    import app
    monkeypatch.delattr(app, "webapp", raising=False)
    from app import webapp

    webapp.main()

    assert recorded["page_config"]["layout"] == "wide"
    assert recorded["tabs"] == ["By program", "Overall results"]
    assert not recorded["errors"]
    all_md = "\n".join(recorded["markdown"])
    assert DISCLAIMER_TEXT in all_md
    assert "synthetic" in all_md
    assert "2026-01-01T00:00:00Z" in all_md
    # Disclaimer appears before the footer
    header_idx = next(i for i, m in enumerate(recorded["markdown"]) if DISCLAIMER_TEXT in m)
    footer_idx = next(i for i, m in enumerate(recorded["markdown"]) if "2026-01-01T00:00:00Z" in m)
    assert header_idx < footer_idx


def test_webapp_handles_missing_data_dir_without_traceback(tmp_path: Path, monkeypatch) -> None:
    fake_st, recorded = _make_fake_streamlit()
    monkeypatch.setitem(sys.modules, "streamlit", fake_st)

    missing_dir = tmp_path / "missing" / "data" / "app"
    monkeypatch.setattr(data_loader, "get_data_dir", lambda: missing_dir)

    sys.modules.pop("app.webapp", None)
    import app
    monkeypatch.delattr(app, "webapp", raising=False)
    from app import webapp

    webapp.main()

    assert recorded["tabs"] == ["By program", "Overall results"]
    all_md = "\n".join(recorded["markdown"])
    assert DISCLAIMER_TEXT in all_md
    assert "metadata.json" in all_md
    error_text = "\n".join(recorded["errors"])
    for expected_file in (
        "forecasts.parquet",
        "cutoffs.parquet",
        "percentile_tables.parquet",
        "results.csv",
        "rq2_mae_by_year.csv",
        "rq3_summary.csv",
    ):
        assert expected_file in error_text


def test_webapp_runs_with_app_dir_on_sys_path(monkeypatch) -> None:
    fake_st, recorded = _make_fake_streamlit()
    monkeypatch.setitem(sys.modules, "streamlit", fake_st)

    app_dir = Path(__file__).resolve().parents[2] / "app"
    monkeypatch.syspath_prepend(str(app_dir))
    sys.modules.pop("data_loader", None)
    sys.modules.pop("ui_constants", None)

    runpy.run_path(str(app_dir / "webapp.py"), run_name="__main__")

    assert recorded["tabs"] == ["By program", "Overall results"]
    assert any(DISCLAIMER_TEXT in m for m in recorded["markdown"])
    assert not recorded["errors"]
