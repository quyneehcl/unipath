"""Shared UI constants, color palette, line/marker styles, and verbatim V5 notes."""

DISCLAIMER_TEXT = (
    "These are 2023–2026 backtest results, not a forecast for the next admission year."
)

METHOD_ORDER: tuple[str, ...] = ("B1", "B2", "PM", "Ridge", "Hybrid")

# Fixed color per series (accessible, colorblind-friendly contrast on light bg)
SERIES_COLORS: dict[str, str] = {
    "Actual": "#1E293B",   # Deep Slate
    "B1": "#64748B",       # Muted Slate
    "B2": "#2563EB",       # Royal Blue
    "PM": "#2E8B7E",       # Teal
    "Ridge": "#E8935E",    # Terracotta Orange
    "Hybrid": "#7C3AED",   # Vivid Violet
}

# Non-color redundant encoding (dash & marker symbol) so meaning is never color-only
SERIES_STYLES: dict[str, dict[str, str]] = {
    "Actual": {"dash": "solid", "symbol": "circle"},
    "B1": {"dash": "dot", "symbol": "square"},
    "B2": {"dash": "dashdot", "symbol": "diamond"},
    "PM": {"dash": "solid", "symbol": "triangle-up"},
    "Ridge": {"dash": "dash", "symbol": "cross"},
    "Hybrid": {"dash": "longdash", "symbol": "star"},
}

F2_FOOTNOTE = (
    "Error > 0 means the forecast is above the actual cutoff. "
    "The closest method on one row is not the best method over the whole test set."
)

SCALE_FORMULA_NOTE = (
    "Note: Converting scores to the 30-point scale does not make different admission "
    "formulas or scales equivalent."
)

RIDGE_HYBRID_SENSITIVITY_NOTE = (
    "Ridge − Hybrid is significant when bootstrapping by program [0.001, 0.233] "
    "but not when bootstrapping by university [−0.050, 0.263]."
)

RQ1_RQ3_NO_COMPARE_NOTE = (
    "Do not compare MAE directly between RQ1 (2023–2026, n = 144) and "
    "RQ3 (2024–2026, n = 108) because they evaluate different test sets."
)

RQ2_2025_NOTE = (
    "Only 2025 is interpreted; in other years x_range < 0.05, so the slope is unstable."
)

RQ2_B00_NOTE = (
    "Dropping B00 flips the sign of PM's slope (0.98 → −1.67); B1's slope stays positive "
    "but grows from 0.46 to 4.24. Without B00 the remaining three combinations span only "
    "0.19 in |ΔlogN|, so neither slope is stable. Slopes are descriptive only; only 2025 "
    "slopes on all four combinations are shown as interpretable."
)
