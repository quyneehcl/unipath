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

METRIC_HELP: dict[str, str] = {
    "MAE": "Mean absolute error: the average miss, in points on the 30-point scale. Lower is better.",
    "within05": "Share of forecasts within half a point of the published cutoff.",
    "MAE_p": (
        "Average miss in percentile terms. Leaves out cutoffs above the top exam score, "
        "whose percentile cannot be placed."
    ),
    "bias": "Average signed error (forecast − actual). Positive means forecasts were too high.",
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

# Design tokens for injected CSS. PM blue is reserved for percentile-mapping elements.
UI_TOKENS: dict[str, str] = {
    "bg": "#F6F8FB",
    "surface": "#FFFFFF",
    "tint": "#EEF3FA",
    "primary": "#2563EB",
    "primary_hover": "#1D4ED8",
    "text": "#17233A",
    "muted": "#5A6880",
    "border": "#DCE3ED",
}

FONT_FAMILY = "Be Vietnam Pro"
CHART_FONT = f"{FONT_FAMILY}, system-ui, sans-serif"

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
@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700&display=swap');

:root {
"""
    + "\n".join(
        f"  --up-{name.replace('_', '-')}: {value};"
        for name, value in UI_TOKENS.items()
    )
    + """
}

html, body, [class*="css"], .stMarkdown, .stApp, button, input, select, textarea {
  font-family: 'Be Vietnam Pro', system-ui, -apple-system, sans-serif;
  color: var(--up-text);
  font-variant-numeric: tabular-nums;
}

.stApp { background-color: var(--up-bg); }

.block-container {
  max-width: 1080px;
  padding-top: 4.75rem;  /* clears the fixed 3.75rem Streamlit header */
  padding-bottom: 3rem;
}

h1, h2, h3, h4 {
  font-family: 'Be Vietnam Pro', system-ui, sans-serif !important;
  color: var(--up-text);
  letter-spacing: -0.015em;
}

/* App bar: product name on the left, the backtest disclaimer under it. */
.up-appbar { display: flex; align-items: baseline; gap: 1rem; flex-wrap: wrap;
  border-bottom: 1px solid var(--up-border); padding-bottom: 0.75rem; margin-bottom: 0.5rem; }
.up-appbar .up-name { font-size: 1.35rem; font-weight: 700; letter-spacing: -0.02em; }
.up-appbar .up-scope { color: var(--up-muted); font-size: 0.92rem; }

/* Top-level tabs: plain text with an underline for the current tab. */
[data-testid="stTabs"] [role="tablist"] { gap: 1.5rem; border-bottom: 1px solid var(--up-border); }
[data-testid="stTabs"] [role="tab"] { padding: 0.6rem 0.1rem; min-height: 44px; min-width: 44px; }
[data-testid="stTabs"] [role="tab"] p { font-size: 1rem; font-weight: 600; color: var(--up-muted); }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] p { color: var(--up-text); }
[data-testid="stTabs"] [data-baseweb="tab-highlight"] { background-color: var(--up-text); }

/* Overview hero: the research question is the headline. */
.up-hero { margin: 1.75rem 0 1.25rem; }
.up-hero h1 { font-size: clamp(2rem, 4.2vw, 3rem); line-height: 1.1; font-weight: 700;
  max-width: 20ch; margin: 0 0 0.9rem; padding: 0; }
.up-lede { font-size: 1.1rem; line-height: 1.6; color: var(--up-muted); max-width: 62ch; }
.up-pm { color: var(--up-primary); font-weight: 600; }

/* "How it works": a real sequence, so the steps are numbered. */
.up-steps { margin: 0; padding-left: 1.3rem; line-height: 1.6; }
.up-steps li { margin-bottom: 0.85rem; padding-left: 0.25rem; }
.up-steps li::marker { color: var(--up-primary); font-weight: 700; }
.up-steps b { font-weight: 600; }

/* Findings: one row per research question, separated by rules, not cards. */
.up-finding { display: grid; grid-template-columns: minmax(0, 1.05fr) minmax(0, 1.6fr) minmax(0, 0.95fr);
  gap: 1.5rem; border-top: 1px solid var(--up-border); padding: 1.35rem 0; }
.up-finding:last-of-type { border-bottom: 1px solid var(--up-border); }
.up-q { font-weight: 600; line-height: 1.4; }
.up-q small { display: block; color: var(--up-muted); font-weight: 500; font-size: 0.85rem; margin-bottom: 0.2rem; }
.up-a { line-height: 1.6; }
.up-fig { font-size: 1.7rem; font-weight: 700; line-height: 1.15; letter-spacing: -0.02em; }
.up-fig-label { color: var(--up-muted); font-size: 0.85rem; line-height: 1.4; margin-top: 0.25rem; }
.up-note { color: var(--up-muted); font-size: 0.9rem; line-height: 1.55; max-width: 75ch; }

/* Results takeaway sentence above each table. */
.up-takeaway { font-size: 1.12rem; line-height: 1.55; max-width: 68ch; margin: 0.25rem 0 1rem; }

[data-testid="stMetricValue"] { font-size: 1.9rem; font-weight: 700; letter-spacing: -0.02em; }
[data-testid="stMetricLabel"] p { color: var(--up-muted); }

[data-testid="stExpander"] details { border-color: var(--up-border); background: var(--up-surface); }

[role="listbox"] [role="option"] { white-space: normal; overflow-wrap: anywhere; }

.st-key-row-heads-up [data-testid="stAlert"] {
  border: 1px solid var(--up-border);
  background-color: var(--up-surface);
  color: var(--up-text);
}

.st-key-technical-notes p { max-width: 70ch; }

:focus-visible { outline: 3px solid var(--up-primary); outline-offset: 2px; }

@media (max-width: 720px) {
  .block-container { padding-left: 0.9rem; padding-right: 0.9rem; }
  .up-finding { grid-template-columns: 1fr; gap: 0.6rem; }
  [data-testid="stTabs"] [role="tablist"] { gap: 0.9rem; }
}
</style>
"""
)
