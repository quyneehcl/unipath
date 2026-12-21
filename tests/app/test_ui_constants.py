from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from app import ui_constants
from app.ui_constants import (
    DISCLAIMER_TEXT,
    F2_FOOTNOTE,
    GLOBAL_CSS,
    METHOD_ORDER,
    RQ1_RQ3_NO_COMPARE_NOTE,
    RQ2_2025_NOTE,
    RQ2_B00_NOTE,
    RIDGE_HYBRID_SENSITIVITY_NOTE,
    SCALE_FORMULA_NOTE,
    SERIES_COLORS,
    SERIES_STYLES,
    UI_TOKENS,
)


def test_shared_labels_cover_methods_metrics_and_known_combinations() -> None:
    assert set(ui_constants.METHOD_LABELS) == set(METHOD_ORDER)
    assert ui_constants.METHOD_LABELS["B1"] == "Baseline 1 (B1)"
    assert ui_constants.METHOD_LABELS["PM"] == "Percentile mapping (PM)"
    assert set(ui_constants.METRIC_LABELS) == {
        "MAE", "within05", "MAE_p", "bias", "diff_MAE",
    }
    assert ui_constants.COMBO_HELP["A00"] == "Mathematics, Physics, Chemistry"
    assert ui_constants.COMBO_HELP["D14"] == "Literature, History, English"


def test_presentation_labels_handle_method_contrasts_and_unknown_combinations() -> None:
    assert ui_constants.method_label("PM-B1") == "PM − B1"
    assert ui_constants.method_label("Ridge - Hybrid") == "Ridge − Hybrid"
    assert ui_constants.combo_label("A00") == "A00"
    assert ui_constants.combo_label("X79") == "X79"
    assert ui_constants.combo_full_label("X79") == "X79 (Literature, English, Computer Science)"
    assert ui_constants.combo_full_label("Z99") == "Z99"
    assert ui_constants.combo_has_english("D01") is True
    assert ui_constants.combo_has_english("A00") is False
    assert ui_constants.field_label("CNTT") == "Information technology (CNTT)"
    assert ui_constants.field_label("Other") == "Other"


def test_format_number_uses_two_or_three_decimals_and_unicode_minus() -> None:
    assert ui_constants.format_number(20.456) == "20.46"
    assert ui_constants.format_number(-0.456) == "−0.46"
    assert ui_constants.format_number(-0.1236, digits=3) == "−0.124"
    assert ui_constants.format_number(None) == "N/A"
    assert ui_constants.format_number(float("nan")) == "N/A"


def test_global_css_uses_theme_tokens_and_accessible_tab_styles() -> None:
    assert '[data-testid="stTabs"] [role="tab"]' in GLOBAL_CSS
    assert "Be Vietnam Pro" in GLOBAL_CSS
    assert "min-width: 44px" in GLOBAL_CSS
    assert "min-height: 44px" in GLOBAL_CSS
    assert ":focus-visible" in GLOBAL_CSS
    assert "font-variant-numeric: tabular-nums" in GLOBAL_CSS
    # Custom classes are used only by the HTML blocks of the Overview and app bar.
    assert ".up-hero" in GLOBAL_CSS and ".up-finding" in GLOBAL_CSS
    assert "linear-gradient" not in GLOBAL_CSS
    assert not {
        "accent",
        "accent_soft",
        "mint",
        "mint_soft",
        "amber_bg",
        "amber_border",
        "amber_text",
        "coral",
        "coral_soft",
    }.intersection(UI_TOKENS)

    def relative_luminance(color: str) -> float:
        channels = [int(color[index : index + 2], 16) / 255 for index in (1, 3, 5)]
        linear = [
            channel / 12.92
            if channel <= 0.04045
            else ((channel + 0.055) / 1.055) ** 2.4
            for channel in channels
        ]
        return sum(weight * channel for weight, channel in zip((0.2126, 0.7152, 0.0722), linear))

    text_luminance = relative_luminance(UI_TOKENS["muted"])
    tint_luminance = relative_luminance(UI_TOKENS["tint"])
    contrast_ratio = (max(text_luminance, tint_luminance) + 0.05) / (
        min(text_luminance, tint_luminance) + 0.05
    )
    assert contrast_ratio >= 4.5


def test_ui_constants_match_v5_copy_and_series_contract() -> None:
    assert DISCLAIMER_TEXT == (
        "These are 2023–2026 backtest results, not a forecast for the next admission year."
    )
    assert METHOD_ORDER == ("B1", "B2", "PM", "Ridge", "Hybrid")

    expected_series = {"Actual", *METHOD_ORDER}
    assert set(SERIES_COLORS) == expected_series
    assert set(SERIES_STYLES) == expected_series
    assert all({"dash", "symbol"}.issubset(style) for style in SERIES_STYLES.values())

    assert F2_FOOTNOTE == (
        "Error > 0 means the forecast is above the actual cutoff. "
        "The closest method on one row is not the best method over the whole test set."
    )
    assert SCALE_FORMULA_NOTE == (
        "Note: Converting scores to the 30-point scale does not make different admission "
        "formulas equivalent across years."
    )
    assert RIDGE_HYBRID_SENSITIVITY_NOTE == (
        "Ridge − Hybrid is significant when bootstrapping by program [0.001, 0.233] "
        "but not when bootstrapping by university [−0.050, 0.263]."
    )
    assert RQ1_RQ3_NO_COMPARE_NOTE == (
        "Do not compare MAE directly across RQ1 (2023–2026, n = 144) and RQ3 "
        "(2024–2026, n = 108): the test years and sample rows differ."
    )
    assert RQ2_2025_NOTE.startswith("Slope lines are drawn for 2025 only.")
    assert "x_range < 0.05" in RQ2_2025_NOTE
    assert RQ2_B00_NOTE == (
        "Dropping B00 flips the sign of PM's slope (0.98 → −1.67); B1's slope stays positive "
        "but grows from 0.46 to 4.24. Without B00 the remaining three combinations span only "
        "0.19 in |ΔlogN|, so neither slope is stable. Slopes are descriptive only; only 2025 "
        "slopes on all four combinations are shown as interpretable."
    )


def test_ridge_chart_color_has_contrast_on_white() -> None:
    color = SERIES_COLORS["Ridge"]

    def relative_luminance(value: str) -> float:
        channels = [int(value[index : index + 2], 16) / 255 for index in (1, 3, 5)]
        linear = [
            channel / 12.92
            if channel <= 0.04045
            else ((channel + 0.055) / 1.055) ** 2.4
            for channel in channels
        ]
        return sum(weight * channel for weight, channel in zip((0.2126, 0.7152, 0.0722), linear))

    contrast_ratio = 1.05 / (relative_luminance(color) + 0.05)

    assert color == "#C2410C"
    assert contrast_ratio >= 3


def test_sample_data_app_has_synthetic_schema_matched_exports(sample_data_app) -> None:
    schemas = {
        "forecasts.parquet": {
            "method", "year", "program_id", "combo", "is_main", "pred", "pred_30", "actual_30",
            "err_30", "abs_err_30", "within05", "p_err", "clamped", "university", "program_name",
            "field", "scale", "cutoff", "dist_id", "p_actual", "p_actual_clamped",
            "formula_change", "flag_cert", "combo_offset", "status", "flag_composite", "prev_year",
            "prev_combo", "prev_cutoff", "prev_scale", "p_prev", "prev_dist_id", "p_shift",
            "formula_change_any",
        },
        "cutoffs.parquet": {
            "year", "program_id", "university", "program_name", "field", "combo_main", "combos",
            "row_type", "cutoff", "scale", "cutoff_30", "formula", "formula_change",
            "formula_change_any", "flag_cert", "combo_offset", "source_url", "note",
        },
        "percentile_tables.parquet": {
            "year", "dist_id", "score", "n_ge", "n_eq", "p_upper", "N",
        },
        "results.csv": {
            "analysis", "test_set", "subset", "period", "year", "field", "method", "metric",
            "value", "ci_lo", "ci_hi", "significant", "n",
        },
        "rq2_mae_by_year.csv": {
            "year", "method", "n", "MAE", "within05", "bias", "ci_lo", "ci_hi", "significant",
        },
        "rq2_by_combo.csv": {
            "year", "combo_group", "method", "n", "abs_dlogN", "d_mean", "d_top10", "MAE",
            "bias",
        },
        "rq2_regression.csv": {
            "sample", "method", "year", "n_rows", "n_groups", "x_range", "slope", "intercept",
        },
        "rq2_rows.csv": {
            "method", "year", "program_id", "university", "program_name", "field", "combo",
            "is_main", "err_30", "prev_dist_id", "N_t", "mean_t", "top10_t", "N_prev",
            "mean_prev", "top10_prev", "dlogN", "abs_dlogN", "d_mean", "d_top10", "dist_id",
            "combo_group", "abs_err",
        },
        "rq2_combo_stats.csv": {"year", "dist_id", "combo", "scale", "N", "mean_30", "top10_30"},
        "rq3_summary.csv": {
            "analysis", "test_set", "subset", "period", "year", "field", "method", "metric",
            "value", "ci_lo", "ci_hi", "significant", "n",
        },
        "rq3_coef_importance.csv": {"Hybrid", "Ridge"},
    }

    metadata = json.loads((sample_data_app / "metadata.json").read_text(encoding="utf-8"))
    assert metadata["pipeline_check"] == "passed"
    assert set(schemas).issubset(metadata["n_rows"])

    tables = {}
    for name, required_columns in schemas.items():
        path = sample_data_app / name
        assert path.is_file()
        table = (
            pd.read_parquet(path)
            if path.suffix == ".parquet"
            else pd.read_csv(path, index_col=0 if name == "rq3_coef_importance.csv" else None)
        )
        assert set(table.columns) == required_columns
        assert len(table) == metadata["n_rows"][name]
        tables[name] = table

    forecasts = tables["forecasts.parquet"]
    assert forecasts["program_id"].str.startswith("synthetic-").all()
    assert forecasts["combo_offset"].dropna().map(lambda value: isinstance(value, str)).all()
    assert forecasts.groupby(["year", "program_id", "combo"])["method"].nunique().eq(5).all()
    assert forecasts["flag_composite"].eq(1).any()
    assert forecasts["p_actual_clamped"].eq(1).any()
    assert forecasts["formula_change"].eq(1).any()
    assert forecasts["status"].isin({"ok_combo_switch", "fallback_main_prev"}).any()
    assert forecasts["clamped"].eq(1).any()
    assert set(forecasts["flag_cert"]) >= {1, 2}

    for table_name in ("results.csv", "rq3_summary.csv"):
        table = tables[table_name]
        assert table["metric"].eq("MAE").any()
        assert table["metric"].eq("diff_MAE").any()
        assert table["ci_lo"].notna().any()

    mae = tables["rq2_mae_by_year.csv"]
    assert set(mae.loc[mae["ci_lo"].isna(), "method"]) >= {"B1", "PM"}
    assert mae.loc[mae["ci_lo"].notna(), "method"].eq("PM-B1").all()
    assert tables["rq2_by_combo.csv"].groupby("year")["combo_group"].nunique().eq(4).all()
    assert not tables["rq2_regression.csv"].empty
    assert not tables["rq2_rows.csv"].empty
    assert not tables["rq3_coef_importance.csv"].empty


def test_about_headline_numbers_match_app_exports() -> None:
    from app import about_content

    data_dir = Path(__file__).resolve().parents[2] / "data" / "app"
    forecasts = pd.read_parquet(data_dir / "forecasts.parquet")
    results = pd.read_csv(data_dir / "results.csv", encoding="utf-8-sig")
    rq2 = pd.read_csv(data_dir / "rq2_mae_by_year.csv", encoding="utf-8-sig")

    assert (
        forecasts["program_id"].nunique(),
        forecasts["university"].nunique(),
        forecasts["field"].nunique(),
    ) == (36, 12, 6)
    rq1_mae = results.loc[
        results["analysis"].eq("main")
        & results["test_set"].eq("RQ1")
        & results["subset"].eq("all")
        & results["period"].eq("2023-2026")
        & results["year"].astype(str).eq("all")
        & results["field"].eq("all")
        & results["metric"].eq("MAE")
        & results["ci_lo"].isna()
    ]
    assert "n=144" in about_content.CONCLUSIONS["RQ1 — Notebook 7a"]
    for _, row in rq1_mae.iterrows():
        assert f"{row['value']:.3f}" in about_content.CONCLUSIONS["RQ1 — Notebook 7a"]
    rq3_mae = results.loc[
        results["analysis"].eq("main")
        & results["test_set"].eq("RQ3")
        & results["subset"].eq("all")
        & results["period"].eq("2024-2026")
        & results["year"].astype(str).eq("all")
        & results["field"].eq("all")
        & results["metric"].eq("MAE")
        & results["ci_lo"].isna()
    ]
    for _, row in rq3_mae.iterrows():
        assert f"{row['value']:.3f}" in about_content.CONCLUSIONS["RQ3 — Notebook 7c"]
    assert "n=108" in about_content.CONCLUSIONS["RQ3 — Notebook 7c"]

    for year in (2025, 2026):
        pm = rq2.loc[
            rq2["year"].eq(year) & rq2["method"].eq("PM") & rq2["ci_lo"].isna(),
            "MAE",
        ].iloc[0]
        assert f"{pm:.3f}" in about_content.CONCLUSIONS["RQ2 — Notebook 7b"]
    assert "not stored in `data/app/`" in about_content.TECHNICAL_NOTES
