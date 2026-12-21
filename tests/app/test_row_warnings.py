from __future__ import annotations

from pathlib import Path
import subprocess
import sys

import pandas as pd
import pytest

from app import data_loader, row_warnings


@pytest.fixture
def forecasts(sample_data_app: Path, monkeypatch) -> pd.DataFrame:
    monkeypatch.setattr(data_loader, "get_data_dir", lambda: sample_data_app)
    result = data_loader.load_forecasts()
    assert result.error is None
    assert isinstance(result.data, pd.DataFrame)
    return result.data


def _case(forecasts: pd.DataFrame, name: str) -> pd.DataFrame:
    return forecasts.loc[forecasts["program_id"] == f"synthetic-{name}"].copy()


def _warnings(rows: pd.DataFrame) -> dict[str, str]:
    return {warning.code: warning.text for warning in row_warnings.build_warnings(rows)}


def test_empty_rows_produce_no_warnings() -> None:
    assert row_warnings.build_warnings(pd.DataFrame()) == []


def test_non_main_warning_formats_nullable_string_offset(forecasts: pd.DataFrame) -> None:
    row_warning = next(
        item for item in row_warnings.build_warnings(_case(forecasts, "simultaneous"))
        if item.code == "non_main"
    )

    assert row_warning.section == "Why this row is different"
    assert "alternate combination's cutoff" in row_warning.text
    assert "offset: +0.50 so với A00" in row_warning.text
    assert "excluded from overall results" in row_warning.text


def test_formula_change_warning_covers_the_selected_rows(forecasts: pd.DataFrame) -> None:
    warning = _warnings(_case(forecasts, "formula-change"))["formula_change"]

    assert "admission formula or score scale changed" in warning
    assert "Ridge and Hybrid have no training row" in warning


def _with_english_combo(rows: pd.DataFrame) -> pd.DataFrame:
    rows = rows.copy()
    rows["combo"] = "A01"
    return rows


def test_certificate_warnings_distinguish_both_flags(forecasts: pd.DataFrame) -> None:
    warnings = _warnings(_with_english_combo(_case(forecasts, "simultaneous")))
    cert2_rows = _case(forecasts, "certificate-2")

    assert "flag_cert1" in warnings
    assert "PM may underpredict" in warnings["flag_cert1"]
    assert "flag_cert2" in _warnings(cert2_rows)
    assert "same basis" in _warnings(cert2_rows)["flag_cert2"]
    assert "too low" not in _warnings(cert2_rows)["flag_cert2"]


def test_composite_warning_explains_robustness_exclusion(forecasts: pd.DataFrame) -> None:
    warning = _warnings(_case(forecasts, "composite"))["composite"]

    assert "2026 cutoff is a composite admission score" in warning
    assert "omitted from the robustness check" in warning


def test_actual_clamped_warning_distinguishes_main_and_non_main_rows(
    forecasts: pd.DataFrame,
) -> None:
    main_warning = _warnings(_case(forecasts, "actual-clamped"))["p_actual_clamped"]
    non_main_warning = _warnings(_case(forecasts, "simultaneous"))["p_actual_clamped"]

    assert "clamped at the table edge" in main_warning
    assert "exclude this row from MAE_p" in main_warning
    assert "edge of the table" in non_main_warning
    assert "kept in MAE" not in non_main_warning
    assert next(
        item for item in row_warnings.build_warnings(_case(forecasts, "actual-clamped"))
        if item.code == "p_actual_clamped"
    ).section == "Note"


def test_clamped_warning_lists_each_affected_method_in_method_order(
    forecasts: pd.DataFrame,
) -> None:
    rows = _case(forecasts, "forecast-clamped")
    rows.loc[rows["method"] == "B1", "clamped"] = 1
    warnings = _warnings(rows)

    assert list(code for code in warnings if code.startswith("clamped_")) == [
        "clamped_B1",
        "clamped_B2",
    ]
    assert "lies outside this year's score table" in warnings["clamped_B1"]
    assert "The forecast itself is unchanged" in warnings["clamped_B2"]
    assert "was clamped" not in warnings["clamped_B1"]


@pytest.mark.parametrize(
    ("name", "status"),
    [
        ("combo-switch", "ok_combo_switch"),
        ("simultaneous", "fallback_main_prev"),
    ],
)
def test_fallback_warning_lists_affected_methods(
    forecasts: pd.DataFrame, name: str, status: str
) -> None:
    rows = _case(forecasts, name)
    assert rows["status"].eq(status).all()

    warning = _warnings(rows)["fallback"]

    assert "use the prior year's main combination" in warning
    assert "B1, B2, PM, Ridge, Hybrid" in warning


def test_simultaneous_flags_return_every_applicable_warning(forecasts: pd.DataFrame) -> None:
    rows = _with_english_combo(_case(forecasts, "simultaneous"))
    rows.loc[rows["method"] == "B1", "flag_cert"] = 2

    assert list(_warnings(rows)) == [
        "non_main",
        "formula_change",
        "flag_cert1",
        "flag_cert2",
        "composite",
        "p_actual_clamped",
        "clamped_PM",
        "fallback",
    ]
    warnings = row_warnings.build_warnings(rows)
    assert all(item.section in {"Why this row is different", "Note"} for item in warnings)
    assert next(item for item in warnings if item.code == "clamped_PM").section == "Note"
    assert not any("less reliable" in item.text.lower() for item in warnings)


def test_row_warnings_import_does_not_shadow_stdlib_warnings() -> None:
    app_dir = Path(__file__).resolve().parents[2] / "app"
    script = (
        "import sys\n"
        "from pathlib import Path\n"
        f"app_dir = Path({str(app_dir)!r}).resolve()\n"
        "sys.path.insert(0, str(app_dir))\n"
        "import warnings\n"
        "import row_warnings\n"
        "assert Path(row_warnings.__file__).resolve() == app_dir / 'row_warnings.py'\n"
        "assert Path(warnings.__file__).resolve().name == 'warnings.py'\n"
        "assert Path(warnings.__file__).resolve().parent != app_dir\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=app_dir.parent,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr


def test_certificate_conversion_note_is_skipped_without_english(forecasts: pd.DataFrame) -> None:
    rows = _case(forecasts, "simultaneous")
    assert rows["combo"].eq("A00").all() and rows["flag_cert"].eq(1).all()

    assert "flag_cert1" not in _warnings(rows)
