"""Shared UI constants, visual tokens, and verbatim V5 copy for UniPath Vietnam."""

from __future__ import annotations

import math

DISCLAIMER_TEXT = (
    "These are 2023–2026 backtest results, not a forecast for the next admission year."
)

METHOD_ORDER: tuple[str, ...] = ("B1", "B2", "PM", "Ridge", "Hybrid")

METHOD_LABELS: dict[str, str] = {
    "B1": "Baseline 1 (B1)",
    "B2": "Baseline 2 (B2)",
    "PM": "Percentile mapping (PM)",
    "Ridge": "Ridge regression",
    "Hybrid": "Hybrid model",
}

METRIC_LABELS: dict[str, str] = {
    "MAE": "Mean absolute error (MAE)",
    "within05": "Within ±0.5 points",
    "MAE_p": "Percentile MAE",
    "bias": "Bias",
    "diff_MAE": "Difference in MAE",
}

COMBO_HELP: dict[str, str] = {
    # Subjects read from the formulas in data/processed/cutoffs_clean.csv.
    "A00": "Mathematics, Physics, Chemistry",
    "A01": "Mathematics, Physics, English",
    "B00": "Mathematics, Chemistry, Biology",
    "B03": "Mathematics, Biology, Literature",
    "B08": "Mathematics, Biology, English",
    "C00": "Literature, History, Geography",
    "C01": "Literature, Mathematics, Physics",
    "C02": "Literature, Mathematics, Chemistry",
    "D01": "Mathematics, Literature, English",
    "D02": "Mathematics, Literature, Russian",
    "D03": "Mathematics, Literature, French",
    "D04": "Mathematics, Literature, Chinese",
    "D06": "Mathematics, Literature, Japanese",
    "D07": "Mathematics, Chemistry, English",
    "D08": "Mathematics, Biology, English",
    "D14": "Literature, History, English",
    "D15": "Literature, Geography, English",
    "D23": "Mathematics, Chemistry, Japanese",
    "D25": "Mathematics, Chemistry, Chinese",
    "D28": "Mathematics, Physics, Japanese",
    "D30": "Mathematics, Physics, Chinese",
    "D33": "Mathematics, Biology, Japanese",
    "D35": "Mathematics, Biology, Chinese",
    "D43": "Literature, Geography, Japanese",
    "D45": "Literature, Geography, Chinese",
    "D63": "Literature, History, Japanese",
    "D65": "Literature, History, Chinese",
    "D78": "Literature, Social Sciences, English",
    "D81": "Literature, Social Sciences, Japanese",
    "D83": "Literature, Social Sciences, Chinese",
    "D90": "Mathematics, Natural Sciences, English",
    "D96": "Mathematics, Social Sciences, English",
    "X02": "Mathematics, Literature, Computer Science",
    "X06": "Mathematics, Physics, Computer Science",
    "X26": "Mathematics, English, Computer Science",
    "X79": "Literature, English, Computer Science",
}

FIELD_LABELS: dict[str, str] = {
    "CNTT": "Information technology (CNTT)",
    "Kinh doanh": "Business (Kinh doanh)",
    "Kỹ thuật": "Engineering (Kỹ thuật)",
    "Ngôn ngữ": "Languages (Ngôn ngữ)",
    "Sư phạm": "Teacher education (Sư phạm)",
    "Sức khỏe": "Health (Sức khỏe)",
}


def method_label(method: str) -> str:
    if method in METHOD_LABELS:
        return METHOD_LABELS[method]
    if method == "PM-B1":
        return "PM − B1"
    return method.replace(" - ", " − ")


def combo_label(combo: str) -> str:
    """Short label (the code itself), for legends and compact captions."""
    return str(combo)


def combo_full_label(combo: str) -> str:
    """Code plus subjects, e.g. 'A00 (Mathematics, Physics, Chemistry)'."""
    subjects = COMBO_HELP.get(combo)
    return f"{combo} ({subjects})" if subjects else str(combo)


def combo_has_english(combo: str) -> bool:
    """True when the combination includes English (used for flag_cert = 1 notes)."""
    return "English" in COMBO_HELP.get(combo, "")


def field_label(field: str) -> str:
    return FIELD_LABELS.get(field, str(field))


def format_number(value: float | int | None, *, digits: int = 2) -> str:
    if value is None or math.isnan(value):
        return "N/A"
    return f"{value:.{digits}f}".replace("-", "−", 1)


SERIES_COLORS: dict[str, str] = {
    "Actual": "#111827",
    "B1": "#6B7280",
    "B2": "#2E8B7E",
    "PM": "#2563EB",
    "Ridge": "#C2410C",
    "Hybrid": "#7C3AED",
}

SERIES_STYLES: dict[str, dict[str, str]] = {
    "Actual": {"dash": "solid", "symbol": "circle", "glyph": "●"},
    "B1": {"dash": "dot", "symbol": "square", "glyph": "■"},
    "B2": {"dash": "dash", "symbol": "diamond", "glyph": "◆"},
    "PM": {"dash": "solid", "symbol": "circle", "glyph": "●"},
    "Ridge": {"dash": "dashdot", "symbol": "triangle-up", "glyph": "▲"},
    "Hybrid": {"dash": "longdash", "symbol": "pentagon", "glyph": "⬟"},
}

# Design tokens for injected CSS (Light academic theme)
UI_TOKENS: dict[str, str] = {
    "bg": "#F6FAFF",
    "surface": "#FFFFFF",
    "tint": "#EEF5FF",
    "primary": "#2563EB",
    "primary_hover": "#1D4ED8",
    "text": "#1E293B",
    "muted": "#475569",
    "border": "#DCE6F5",
}

# Required V5 verbatim notes & footnotes
F2_FOOTNOTE: str = (
    "Error > 0 means the forecast is above the actual cutoff. "
    "The closest method on one row is not the best method over the whole test set."
)

SCALE_FORMULA_NOTE: str = (
    "Note: Converting scores to the 30-point scale does not make different admission "
    "formulas equivalent across years."
)

RIDGE_HYBRID_SENSITIVITY_NOTE: str = (
    "Ridge − Hybrid is significant when bootstrapping by program [0.001, 0.233] "
    "but not when bootstrapping by university [−0.050, 0.263]."
)

RQ1_RQ3_NO_COMPARE_NOTE: str = (
    "Do not compare MAE directly across RQ1 (2023–2026, n = 144) and RQ3 "
    "(2024–2026, n = 108): the test years and sample rows differ."
)

RQ2_2025_NOTE: str = (
    "Slope lines are drawn for 2025 only. In the other years the four combinations differ "
    "by less than 0.05 in |ΔlogN| (x_range < 0.05), so their slopes are unstable and are "
    "not drawn or interpreted."
)

RQ2_B00_NOTE: str = (
    "Dropping B00 flips the sign of PM's slope (0.98 → −1.67); B1's slope stays "
    "positive but grows from 0.46 to 4.24. Without B00 the remaining three "
    "combinations span only 0.19 in |ΔlogN|, so neither slope is stable. Slopes "
    "are descriptive only; only 2025 slopes on all four combinations are shown as "
    "interpretable."
)
GLOBAL_CSS: str = (
    """<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Nunito:wght@600;700;800&display=swap');

:root {
"""
    + "\n".join(
        f"  --up-{name.replace('_', '-')}: {value};"
        for name, value in UI_TOKENS.items()
    )
    + """
}

html, body, [class*="css"] {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
  color: var(--up-text);
  font-variant-numeric: tabular-nums;
}

.stApp {
  background-color: var(--up-bg);
}

.block-container {
  max-width: 1120px;
  padding-top: 1.25rem;
  padding-bottom: 2.5rem;
}

h1, h2, h3 {
  font-family: 'Nunito', 'Inter', sans-serif !important;
  color: var(--up-text);
  letter-spacing: -0.01em;
}

[role="tablist"] {
  gap: 0.6rem;
  background: transparent;
  margin-bottom: 0.75rem;
}

[role="tab"][data-testid="stTab"] {
  min-width: 44px;
  min-height: 44px;
  padding: 0.55rem 1.25rem !important;
  border-radius: 999px !important;
  background-color: var(--up-surface) !important;
  border: 1.5px solid var(--up-border) !important;
  color: var(--up-muted) !important;
  font-family: 'Nunito', sans-serif !important;
  font-weight: 700 !important;
  font-size: 0.98rem !important;
  transition: all 0.15s ease;
}

[role="tab"][data-testid="stTab"]:hover {
  border-color: var(--up-primary-hover) !important;
  color: var(--up-primary-hover) !important;
}

[role="tab"][data-testid="stTab"][aria-selected="true"] {
  background-color: var(--up-primary) !important;
  border-color: var(--up-primary) !important;
  color: var(--up-surface) !important;
  box-shadow: 0 3px 10px rgba(37, 99, 235, 0.22);
}

[role="listbox"] [role="option"] {
  white-space: normal;
  overflow-wrap: anywhere;
}

.st-key-row-heads-up [data-testid="stAlert"] {
  border: 1px solid var(--up-muted);
  background-color: var(--up-tint);
  color: var(--up-text);
}

.st-key-technical-notes p {
  max-width: 70ch;
}

:focus-visible {
  outline: 3px solid var(--up-primary);
  outline-offset: 2px;
}

@media (max-width: 640px) {
  .block-container {
    padding-left: 0.75rem;
    padding-right: 0.75rem;
  }
  [role="tab"][data-testid="stTab"] {
    padding: 0.45rem 0.9rem !important;
    font-size: 0.9rem !important;
  }
}
</style>
"""
)
