"""Shared UI constants, visual tokens, and verbatim V5 copy for UniPath Vietnam."""

from __future__ import annotations

DISCLAIMER_TEXT = (
    "These are 2023–2026 backtest results, not a forecast for the next admission year."
)

METHOD_ORDER: tuple[str, ...] = ("B1", "B2", "PM", "Ridge", "Hybrid")

SERIES_COLORS: dict[str, str] = {
    "Actual": "#111827",
    "B1": "#6B7280",
    "B2": "#2E8B7E",
    "PM": "#2563EB",
    "Ridge": "#E8935E",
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
    "accent": "#FFC83D",
    "accent_soft": "#FFF6D6",
    "mint": "#22C7A9",
    "mint_soft": "#E3F9F4",
    "amber_bg": "#FFF4D6",
    "amber_border": "#F5B301",
    "amber_text": "#5C4300",
    "coral": "#FF6B6B",
    "coral_soft": "#FFE8E8",
    "text": "#1E293B",
    "muted": "#64748B",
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
    "Only 2025 is interpreted; in other years x_range < 0.05, so the slope is unstable."
)

RQ2_B00_NOTE: str = (
    "Dropping B00 flips the sign of PM's slope (0.98 → −1.67); B1's slope stays "
    "positive but grows from 0.46 to 4.24. Without B00 the remaining three "
    "combinations span only 0.19 in |ΔlogN|, so neither slope is stable. Slopes "
    "are descriptive only; only 2025 slopes on all four combinations are shown as "
    "interpretable."
)
GLOBAL_CSS: str = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Nunito:wght@600;700;800&display=swap');

:root {
  --up-bg: #F6FAFF;
  --up-card: #FFFFFF;
  --up-tint: #EEF5FF;
  --up-primary: #2563EB;
  --up-primary-hover: #1D4ED8;
  --up-accent: #FFC83D;
  --up-mint: #22C7A9;
  --up-mint-soft: #E3F9F4;
  --up-amber-bg: #FFF4D6;
  --up-amber-border: #F5B301;
  --up-amber-text: #5C4300;
  --up-coral: #FF6B6B;
  --up-coral-soft: #FFE8E8;
  --up-text: #1E293B;
  --up-muted: #64748B;
  --up-border: #DCE6F5;
}

html, body, [class*="css"] {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
  color: var(--up-text);
}

.stApp {
  background-color: var(--up-bg);
}

.block-container {
  max-width: 1120px;
  padding-top: 1.25rem;
  padding-bottom: 2.5rem;
}

h1, h2, h3, .up-heading {
  font-family: 'Nunito', 'Inter', sans-serif !important;
  color: var(--up-text);
  letter-spacing: -0.01em;
}

/* Hero header card */
.up-hero {
  background: linear-gradient(125deg, #DCEBFF 0%, #EEF5FF 55%, #FFF6D6 100%);
  border: 1px solid var(--up-border);
  border-radius: 16px;
  padding: 1.25rem 1.5rem;
  box-shadow: 0 4px 16px rgba(37, 99, 235, 0.06);
  margin-bottom: 0.75rem;
}
.up-hero-title {
  font-family: 'Nunito', sans-serif;
  font-size: clamp(1.6rem, 3vw, 2rem);
  font-weight: 800;
  margin: 0 0 0.25rem 0;
  color: #1E293B;
  display: flex;
  align-items: center;
  gap: 0.5rem;
}
.up-hero-sub {
  font-size: 0.98rem;
  color: #475569;
  margin: 0;
}

/* Always-visible yellow disclaimer banner */
.up-disclaimer {
  background: #FFF6D6;
  border: 1.5px solid #F5B301;
  border-left: 5px solid #F5B301;
  border-radius: 12px;
  padding: 0.65rem 1rem;
  color: #5C4300;
  font-size: 0.92rem;
  font-weight: 600;
  margin-bottom: 1rem;
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

/* Generic card container */
.up-card {
  background: var(--up-card);
  border: 1px solid var(--up-border);
  border-radius: 14px;
  padding: 1rem 1.2rem;
  box-shadow: 0 2px 10px rgba(30, 41, 59, 0.04);
  margin-bottom: 1rem;
}

/* Warning panel (F5) */
.up-warning-box {
  background: var(--up-amber-bg);
  border: 1px solid var(--up-amber-border);
  border-left: 5px solid var(--up-amber-border);
  border-radius: 12px;
  padding: 0.85rem 1.1rem;
  color: var(--up-amber-text);
  margin-bottom: 1rem;
}
.up-warning-title {
  font-family: 'Nunito', sans-serif;
  font-weight: 800;
  font-size: 0.96rem;
  margin: 0 0 0.35rem 0;
}
.up-warning-list {
  margin: 0;
  padding-left: 1.1rem;
  font-size: 0.9rem;
  line-height: 1.5;
}

/* Error / Blocker card (RQ3 unequal n, missing file) */
.up-error-box {
  background: var(--up-coral-soft);
  border: 1.5px solid var(--up-coral);
  border-left: 5px solid var(--up-coral);
  border-radius: 12px;
  padding: 0.85rem 1.1rem;
  color: #7F1D1D;
  font-size: 0.92rem;
  margin-bottom: 1rem;
}

/* Soft info note */
.up-info-note {
  background: var(--up-tint);
  border: 1px solid #BFDBFE;
  border-radius: 10px;
  padding: 0.65rem 0.95rem;
  color: #1E3A8A;
  font-size: 0.88rem;
  margin: 0.5rem 0 0.9rem 0;
}

/* Pill-style Tabs with large tap targets */
div[data-baseweb="tab-list"] {
  gap: 0.6rem;
  background: transparent;
  margin-bottom: 0.75rem;
}
button[data-baseweb="tab"] {
  min-height: 44px;
  padding: 0.55rem 1.25rem !important;
  border-radius: 999px !important;
  background-color: #FFFFFF !important;
  border: 1.5px solid #DCE6F5 !important;
  color: #475569 !important;
  font-family: 'Nunito', sans-serif !important;
  font-weight: 700 !important;
  font-size: 0.98rem !important;
  transition: all 0.15s ease;
}
button[data-baseweb="tab"]:hover {
  border-color: #93C5FD !important;
  color: #1D4ED8 !important;
}
button[data-baseweb="tab"][aria-selected="true"] {
  background-color: #2563EB !important;
  border-color: #2563EB !important;
  color: #FFFFFF !important;
  box-shadow: 0 3px 10px rgba(37, 99, 235, 0.22);
}
div[data-baseweb="tab-highlight"] {
  display: none !important;
}

/* Forecast Table (F2) */
.up-table-wrap {
  width: 100%;
  overflow-x: auto;
  border: 1px solid var(--up-border);
  border-radius: 14px;
  background: #FFFFFF;
  box-shadow: 0 2px 10px rgba(30, 41, 59, 0.04);
}
.up-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.94rem;
  min-width: 560px;
}
.up-table th {
  background: #EEF5FF;
  color: #1E293B;
  font-family: 'Nunito', sans-serif;
  font-weight: 700;
  padding: 0.7rem 0.9rem;
  border-bottom: 1.5px solid #DCE6F5;
  text-align: left;
  white-space: nowrap;
}
.up-table th.num, .up-table td.num {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.up-table td {
  padding: 0.7rem 0.9rem;
  border-bottom: 1px solid #EEF5FF;
  vertical-align: middle;
}
.up-table tr:last-child td {
  border-bottom: none;
}
.up-table tr.is-best td {
  background: #E3F9F4;
}
.up-badge-best {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  background: #22C7A9;
  color: #FFFFFF;
  font-size: 0.74rem;
  font-weight: 700;
  padding: 0.14rem 0.5rem;
  border-radius: 999px;
  margin-left: 0.45rem;
  white-space: nowrap;
}
.up-method-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-weight: 700;
}
.up-na {
  color: #64748B;
  font-style: italic;
  cursor: help;
}
.up-ok {
  color: #0F766E;
  font-weight: 700;
}
.up-no {
  color: #B91C1C;
  font-weight: 700;
}
.up-footnote {
  font-size: 0.84rem;
  color: #64748B;
  margin-top: 0.45rem;
  line-height: 1.45;
}

/* PM explanation card (F4) */
.up-pm-explain {
  background: #EEF5FF;
  border: 1px solid #BFDBFE;
  border-radius: 12px;
  padding: 0.85rem 1.05rem;
  font-size: 0.94rem;
  line-height: 1.55;
  color: #1E293B;
  margin-top: 0.65rem;
}

/* Footer */
.up-footer {
  margin-top: 2rem;
  padding-top: 0.9rem;
  border-top: 1px solid var(--up-border);
  font-size: 0.82rem;
  color: #64748B;
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 0.5rem;
}

/* Mobile 375px refinements */
@media (max-width: 640px) {
  .block-container {
    padding-left: 0.75rem;
    padding-right: 0.75rem;
  }
  .up-hero {
    padding: 1rem 1.1rem;
  }
  .up-table {
    font-size: 0.88rem;
  }
  button[data-baseweb="tab"] {
    padding: 0.45rem 0.9rem !important;
    font-size: 0.9rem !important;
  }
}
</style>
"""
