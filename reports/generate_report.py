"""Rebuild the final report (reports/report.pdf) from reports/report.md with one command.

    python reports/generate_report.py           # full rebuild: analysis, tables, figures, PDF (~30 s)
    python reports/generate_report.py --fast    # skip the analysis scripts, reuse reports/*.csv

Steps
  1. Re-run the analysis scripts (evaluate, rq1, rq2_reform, rq3_7c) on data/processed/.
  2. Rewrite every table in report.md between <!-- table: name --> and <!-- /table --> from the CSVs.
  3. Redraw reports/figures/report_fig*.png.
  4. Check that the statistics quoted in the text equal the computed ones; stop if one does not.
  5. Convert report.md to report.pdf (12 pt Times New Roman, 2.5 cm margins, A4) and check that the
     main report, title page included, is at most 10 pages.

Needs only `pip install -r requirements.txt`: pandoc and the Typst typesetter come as Python
packages, so no LaTeX installation is required.
"""
import argparse
import re
import subprocess
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypandoc
import typst

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
PROC = ROOT / "data" / "processed"
MD = REPORTS / "report.md"
PDF = REPORTS / "report.pdf"
MAX_MAIN_PAGES = 10

SCRIPTS = ["evaluate.py", "rq1.py", "rq2_reform.py", "rq3_7c.py"]
METHODS = ["B1", "B2", "PM", "Ridge", "Hybrid"]
COMBOS = {"A00": "A00|T+L+H", "C00": "C00|V+Su+D", "D01": "D01|V+T+A", "B00": "B00|T+H+S"}
FIELDS = {"CNTT": "Information Technology", "Kinh doanh": "Business", "Kỹ thuật": "Engineering",
          "Ngôn ngữ": "Languages", "Sư phạm": "Education", "Sức khỏe": "Health"}
# Okabe-Ito colours (distinguishable with colour-vision deficiency)
COLOR = {"B1": "#7F7F7F", "B2": "#E69F00", "PM": "#0072B2", "Ridge": "#CC79A7", "Hybrid": "#009E73"}
MARKER = {"B1": "o", "B2": "s", "PM": "D", "Ridge": "^", "Hybrid": "v"}


# ---------- number formatting ----------
def num(x, nd=3, sign=False):
    """Round half up; use a real minus sign."""
    d = Decimal(repr(round(float(x), 9))).quantize(Decimal(1).scaleb(-nd), ROUND_HALF_UP)
    s = f"{abs(d):.{nd}f}"
    if d < 0:
        return "−" + s
    return "+" + s if sign and d > 0 else s


def pct(x, nd=1):
    return num(100 * x, nd) + "%"


def ci(lo, hi, nd=3):
    return f"[{num(lo, nd)}, {num(hi, nd)}]"


def md_table(header, rows, align):
    line = lambda cells: "| " + " | ".join(str(c) for c in cells) + " |"
    rule = "|" + "|".join({"l": ":---", "r": "---:", "c": ":---:"}[a] for a in align) + "|"
    return "\n".join([line(header), rule] + [line(r) for r in rows])


def bold_min(values, nd=3):
    low = min(values)
    return [f"**{num(v, nd)}**" if v == low else num(v, nd) for v in values]


# ---------- data ----------
class Data:
    def __init__(self):
        read = lambda name: pd.read_csv(REPORTS / name, encoding="utf-8-sig")
        self.res = pd.read_csv(REPORTS / "results.csv", encoding="utf-8-sig",
                               dtype={"year": str, "field": str})
        self.rob, self.stab = read("rq1_robustness.csv"), read("rq1_stability.csv")
        self.rho, self.rq1ci = read("rq1_stability_rho.csv"), read("rq1_ci.csv")
        self.year, self.combo = read("rq2_mae_by_year.csv"), read("rq2_by_combo.csv")
        self.stats, self.reg = read("rq2_combo_stats.csv"), read("rq2_regression.csv")
        self.coefs = read("ml_coefs.csv")
        self.pt = pd.read_parquet(PROC / "percentile_tables.parquet")
        pm = pd.read_csv(PROC / "forecasts_pm.csv")
        self.pm = pm[(pm["is_main"] == 1) & pm["year"].between(2023, 2026)]

    def get(self, test_set, method, metric, analysis="main", subset="all", year="all", field="all"):
        """One row of results.csv for the whole period of the test set (with its CI if it has one)."""
        r, period = self.res, {"RQ1": "2023-2026", "RQ3": "2024-2026"}[test_set]
        q = r[(r.test_set == test_set) & (r.method == method) & (r.metric == metric)
              & (r.analysis == analysis) & (r.subset == subset) & (r.year == year)
              & (r.field == field) & (r.period == period)]
        if q.empty:
            raise KeyError((test_set, method, metric, analysis, subset, year, field))
        return q.sort_values("ci_lo", na_position="last").iloc[0]

    def val(self, *a, **k):
        return self.get(*a, **k)["value"]

    def diff(self, test_set, method, **k):
        r = self.get(test_set, method, "diff_MAE", **k)
        return num(r.value, sign=True), ci(r.ci_lo, r.ci_hi)

    def spread(self, year, combo):
        """SD and IQR of a combination's plain three-subject sum."""
        d = self.pt[(self.pt.year == year) & (self.pt.dist_id == COMBOS[combo])].sort_values("score")
        s, n = d.score.to_numpy(), d.n_eq.to_numpy()
        mean = np.average(s, weights=n)
        cum = np.cumsum(n) / n.sum()
        q = lambda p: s[np.searchsorted(cum, p)]
        return np.sqrt(np.average((s - mean) ** 2, weights=n)), q(0.75) - q(0.25)

    def pool(self, year, combo):
        d = self.stats
        return d[(d.year == year) & (d.dist_id == COMBOS[combo])].iloc[0]


# ---------- tables ----------
def tables(d: Data) -> dict:
    t = {}
    names = {"MAE": "MAE", "within05": "Within ±0.5", "MAE_p": "MAE_p", "bias": "Bias"}
    keys = set(d.res.metric)
    w05 = next(k for k in keys if k.lower().startswith("within"))

    def overall(ts, methods):
        mae = bold_min([d.val(ts, m, "MAE") for m in methods])
        return [[m, a, pct(d.val(ts, m, w05)), num(d.val(ts, m, "MAE_p")),
                 num(d.val(ts, m, "bias"), sign=True)] for m, a in zip(methods, mae)]

    def with_diff(ts, methods, comps):
        rows = overall(ts, methods)
        for r in rows:
            c = comps.get(r[0])
            if c:
                r += [" ".join(d.diff(ts, c)),
                      d.diff(ts, c, analysis="sensitivity", subset="cluster_university")[1]]
            else:
                r += ["–", "–"]
        return rows

    head = ["Method", "MAE", "Within ±0.5", "MAE_p", "Bias"]
    t["rq1_overall"] = md_table(
        head + ["PM − method in MAE [95% CI]", "CI, university clusters"],
        with_diff("RQ1", ["B1", "B2", "PM"], {"B1": "PM - B1", "B2": "PM - B2"}), "lrrrrrr")
    t["rq3_overall"] = md_table(head, overall("RQ3", METHODS), "lrrrr")

    labels = {"main": "All rows", "drop_flag_cert2": "Without certificate-bonus rows",
              "drop_composite2026": "Without 2026 composite scores",
              "drop_formula_change": "Without formula changes*"}
    rows = []
    for key, lab in labels.items():
        s = d.rob[d.rob.subset == key]
        g = lambda metric, m: s[(s.metric == metric) & (s.method == m)].iloc[0]
        row = [lab, int(g("MAE", "PM").n)] + bold_min([g("MAE", m).value for m in ["B1", "B2", "PM"]])
        for c in ["PM - B1", "PM - B2"]:
            x = g("diff_MAE", c)
            row.append(f"{num(x.value, sign=True)} {ci(x.ci_lo, x.ci_hi, 2)}")
        rows.append(row)
    t["rq1_robustness"] = md_table(["Rows used", "n", "B1", "B2", "PM", "PM − B1", "PM − B2"],
                                   rows, "lrrrrrr")

    rows = []
    for y in range(2023, 2027):
        g = lambda m: d.year[(d.year.year == y) & (d.year.method == m)].iloc[0]
        b, p, x = g("B1"), g("PM"), g("PM-B1")
        rows.append([y, num(b.MAE), num(p.MAE), pct(b.within05), pct(p.within05),
                     f"{num(x.MAE, sign=True)} {ci(x.ci_lo, x.ci_hi, 2)}"])
    t["rq2_year"] = md_table(["Year", "MAE, B1", "MAE, PM", "Within ±0.5, B1", "Within ±0.5, PM",
                              "PM − B1 in MAE [95% CI]"], rows, "lrrrrr")

    rows = []
    for c in COMBOS:
        g = lambda m: d.combo[(d.combo.year == 2025) & (d.combo.combo_group == c)
                              & (d.combo.method == m)].iloc[0]
        n0, n1 = d.pool(2024, c).N, d.pool(2025, c).N
        rows.append([c, int(g("PM").n), f"{n0:,.0f} → {n1:,.0f}", num(g("PM").abs_dlogN, 2),
                     f"{num(d.spread(2024, c)[0], 2)} → {num(d.spread(2025, c)[0], 2)}"]
                    + [f"{num(g(m).MAE, 2)} ({num(g(m).bias, 2, True)})" for m in ["B1", "PM"]])
    t["rq2_combo"] = md_table(["Combination", "Programs", "Candidates, 2024 → 2025", "Abs. Δlog N",
                               "SD of scores", "B1", "PM"], rows, "lrrrrrr")

    rows = []
    for y in ["2024", "2025", "2026"]:
        mae = bold_min([d.val("RQ3", m, "MAE", year=y) for m in METHODS])
        rows.append([y] + [f"{a} ({num(d.val('RQ3', m, 'bias', year=y), 2, True)})"
                           for m, a in zip(METHODS, mae)])
    t["rq3_year"] = md_table(["Year"] + METHODS, rows, "lrrrrr")

    def by_field(ts, methods):
        return [[en] + bold_min([d.val(ts, m, "MAE", analysis="by_field", field=f) for m in methods])
                for f, en in FIELDS.items()]
    t["rq1_field"] = md_table(["Field", "B1", "B2", "PM"], by_field("RQ1", ["B1", "B2", "PM"]), "lrrr")
    t["rq3_field"] = md_table(["Field"] + METHODS, by_field("RQ3", METHODS), "lrrrrr")
    t["rq3_within"] = md_table(["Year"] + METHODS, [
        [y] + [pct(d.val("RQ3", m, w05, year=y)) for m in METHODS]
        for y in ["2024", "2025", "2026"]], "lrrrrr")
    return t


# ---------- figures ----------
def style():
    plt.rcParams.update({
        "font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
        "font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9, "legend.fontsize": 8.5,
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
        "grid.color": "#DDDDDD", "grid.linewidth": 0.6, "axes.axisbelow": True,
        "legend.frameon": False, "savefig.dpi": 220})


def lines_by_year(ax, d, ts, methods, years):
    for m in methods:
        ax.plot(years, [d.val(ts, m, "MAE", year=str(y)) for y in years], color=COLOR[m],
                marker=MARKER[m], markersize=4.5, linewidth=1.5, label=m)
    ax.set_xticks(years)
    ax.set(xlabel="Test year", ylabel="MAE (points)")


def bars(ax, groups, series, width=0.26):
    for i, (m, v) in enumerate(series.items()):
        x = np.arange(len(groups)) + (i - (len(series) - 1) / 2) * width
        ax.bar(x, v, width * 0.94, color=COLOR[m], label=m)
        for a, b in zip(x, v):
            ax.text(a, b + 0.03, num(b, 2), ha="center", fontsize=7.5)
    ax.set_xticks(range(len(groups)), groups)
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("MAE (points)")


def figures(d: Data):
    style()
    # Figure 1 (RQ1)
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.3, 2.6))
    lines_by_year(a, d, "RQ1", ["B1", "B2", "PM"], [2023, 2024, 2025, 2026])
    a.axvline(2024.5, color="#555555", linestyle=":", linewidth=1)
    a.text(2024.45, 1.085, "2025 reform", ha="right", va="top", fontsize=8, color="#555555")
    a.set_ylim(0.6, 1.1)
    a.set_title("(a) MAE by test year")
    s = d.stab[d.stab.grouping == "tercile"].set_index("group").loc[["stable", "middle", "unstable"]]
    bars(b, ["Stable", "Middle", "Unstable"], {m: s[m].tolist() for m in ["B1", "B2", "PM"]})
    b.set(ylim=(0, 1.75), xlabel="Shift in the cutoff's percentile (terciles)")
    b.set_title("(b) MAE by percentile stability")
    b.legend(loc="upper left", ncol=3, columnspacing=1, handlelength=1.2)
    save(fig, 1)

    # Figure 2 (RQ2)
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.3, 2.6))
    look = {"A00": ("#0072B2", "o"), "B00": ("#D55E00", "s"), "C00": ("#009E73", "^"),
            "D01": ("#7F7F7F", "D")}
    years = list(range(2021, 2027))
    for c, (col, mk) in look.items():
        a.plot(years, [d.pool(y, c).N / 1000 for y in years], color=col, marker=mk, markersize=4,
               linewidth=1.5, label=c)
    a.set_yscale("log")
    a.set_yticks([50, 100, 200, 400, 800], ["50", "100", "200", "400", "800"])
    a.minorticks_off()
    a.set_xticks(years)
    a.set(xlabel="Exam year", ylabel="Candidates (thousands, log scale)", ylim=(38, 1100))
    a.set_title("(a) Candidates per combination")
    a.legend(loc="lower left", ncol=2, columnspacing=1, handlelength=1.6)
    c25 = d.combo[d.combo.year == 2025]
    order = list(COMBOS)
    val = lambda m: [c25[(c25.combo_group == c) & (c25.method == m)].MAE.iloc[0] for c in order]
    lab = [f"{c}\n({num(c25[c25.combo_group == c].abs_dlogN.iloc[0], 2)})" for c in order]
    bars(b, lab, {m: val(m) for m in ["B1", "PM"]}, 0.38)
    b.set(ylim=(0, 2.45), xlabel="Combination (|Δlog N| from 2024 to 2025)")
    b.set_title("(b) MAE in 2025 by combination")
    b.legend(loc="upper left", ncol=2, columnspacing=1, handlelength=1.2)
    save(fig, 2)

    # Figure 3 (RQ3)
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.3, 2.75), gridspec_kw={"width_ratios": [1.15, 1]})
    comps = ["Hybrid - PM", "Ridge - PM", "Ridge - Hybrid"]
    for off, kw, col, mk, lab in [
            (-0.13, {}, "#0072B2", "o", "programs as clusters (36)"),
            (0.13, dict(analysis="sensitivity", subset="cluster_university"), "#D55E00", "s",
             "universities as clusters (12)")]:
        r = [d.get("RQ3", c, "diff_MAE", **kw) for c in comps]
        v = np.array([x.value for x in r])
        a.errorbar(v, np.arange(3) + off, xerr=[v - [x.ci_lo for x in r], [x.ci_hi for x in r] - v],
                   fmt=mk, color=col, markersize=4.5, capsize=2.5, linewidth=1.3, label=lab)
    a.axvline(0, color="black", linestyle="--", linewidth=0.9)
    a.set_yticks(range(3), [c.replace(" - ", " − ") for c in comps])
    a.set(ylim=(2.45, -1.15), xlabel="Difference in MAE (points)")
    a.grid(axis="y", visible=False)
    a.set_title("(a) Paired differences, 95% CI")
    a.legend(loc="upper left", handlelength=1.4, labelspacing=0.2, frameon=True, framealpha=1,
             edgecolor="none", borderpad=0.2)
    lines_by_year(b, d, "RQ3", METHODS, [2024, 2025, 2026])
    b.set(ylim=(0.64, 1.24))
    b.set_title("(b) MAE by test year")
    b.legend(loc="upper left", ncol=3, columnspacing=0.9, handlelength=1.5, labelspacing=0.2)
    save(fig, 3)


def save(fig, i):
    fig.tight_layout(w_pad=1.6)
    fig.savefig(FIGURES / f"report_fig{i}.png")
    plt.close(fig)


# ---------- statistics quoted in the text ----------
def claims(d: Data) -> list:
    """(what, text that must appear in report.md), computed from the result files."""
    out = []
    add = lambda what, s: out.append((what, s))
    for c in ["PM - B1", "PM - B2"]:
        add(f"RQ1 {c}", " ".join(d.diff("RQ1", c)))
        x = d.rq1ci[(d.rq1ci.metric == "diff_MAE_p") & (d.rq1ci.method == c)].iloc[0]
        add(f"RQ1 {c} MAE_p", f"{num(x.value, sign=True)} {ci(x.ci_lo, x.ci_hi)}")
    for c in ["Hybrid - PM", "Ridge - PM", "Ridge - Hybrid"]:
        add(f"RQ3 {c}", " ".join(d.diff("RQ3", c)))
    add("RQ3 Ridge - Hybrid, universities",
        d.diff("RQ3", "Ridge - Hybrid", analysis="sensitivity", subset="cluster_university")[1])
    for i, what in enumerate(["PM error", "advantage over B1", "advantage over B2"]):
        x = d.rho.iloc[i]
        add(f"Spearman {what}", f"{num(x.rho, 2)} {ci(x.ci_lo, x.ci_hi, 2)}")
    s = d.stab.set_index(["grouping", "group"]).sort_index()
    for g in ["stable", "unstable"]:
        for m in ["B1", "B2", "PM"]:
            add(f"tercile {g} {m}", num(s.loc[("tercile", g), m].iloc[0]))
    for m in ["B1", "B2", "PM"]:
        add(f"last year's stable tercile {m}", num(s.loc[("lag_tercile", "stable"), m].iloc[0]))
        add(f"formula change {m}", num(d.val("RQ1", m, "MAE", "descriptive", "formula_change1")))
    for m in ["Ridge", "Hybrid"]:
        add(f"formula change {m}", num(d.val("RQ3", m, "MAE", "descriptive", "formula_change1")))
    for sub in ["drop_flag_cert2", "drop_composite2026"]:
        for m in ["PM", "Hybrid"]:
            add(f"RQ3 {sub} {m}", num(d.val("RQ3", m, "MAE", "robustness", sub)))
    half = d.stab[d.stab.grouping == "band_half"]
    for h in ["more stable half", "less stable half"]:
        v = half[half.subgroup == h].PM_beats_B1
        add(f"PM beats B1, {h}", f"{num(v.min(), 0)}–{num(v.max(), 0)}%")
    keep = d.val("RQ1", "PM", "MAE", "sensitivity", "keep_ct2006", year="2025")
    add("ct2006 sensitivity", f"{num(d.val('RQ1', 'PM', 'MAE', year='2025'))} to {num(keep)}")
    for m in ["B2", "PM", "Hybrid"]:
        add(f"Business {m}", num(d.val("RQ3", m, "MAE", analysis="by_field", field="Kinh doanh")))
    r = d.reg[d.reg.year == 2025].set_index(["sample", "method"]).slope
    for smp in ["all", "2025_drop_B00"]:
        for m in ["B1", "PM"]:
            add(f"slope {smp} {m}", num(r[(smp, m)], 2, True))
    b = d.pm[(d.pm.year == 2025) & (d.pm.combo == "B00")]
    nursing = b[b.program_id.str.endswith("_7720301")]
    for v in sorted(nursing.err_30):
        add("nursing error", num(v, 2))
    add("B00 without nursing", num(b.drop(nursing.index).err_30.abs().mean(), 2))
    top = d.pm[(d.pm.year == 2026) & (d.pm.p_actual_clamped == 1)]
    rest = d.pm[(d.pm.year == 2026) & (d.pm.p_actual_clamped != 1)]
    add("2026 PM without C00", num(rest.err_30.abs().mean(), 2))
    n = d.pm[(d.pm.year == 2025) & d.pm.program_id.str.startswith("NEU")]
    above = lambda y, dist, c: d.pt.loc[(d.pt.year == y) & (d.pt.dist_id == dist)
                                        & (d.pt.score > c + 1e-9), "n_eq"].sum()
    ratio = pd.Series([above(2025, r.dist_id, r.cutoff) / above(2024, r.prev_dist_id, r.prev_cutoff)
                       for r in n.itertuples()])      # candidates strictly above each cutoff
    add("NEU candidates above cutoff", f"{num(ratio.min(), 1)} to {num(ratio.max(), 1)} times")
    for m in ["PM", "B2", "Hybrid"]:
        w = next(k for k in set(d.res.metric) if k.lower().startswith("within"))
        add(f"RQ3 within 0.5 {m}", pct(d.val("RQ3", m, w)))
    assert len(top) == 2
    return out


def check_text(d: Data, md: str):
    text = re.sub(r"<!-- table: .*?<!-- /table -->", "", md, flags=re.S)
    text = re.sub(r"\s+", " ", text)
    items = claims(d)
    bad = [f"  {what}: computed {s}, not found in the text" for what, s in items if s not in text]
    if bad:
        sys.exit("report.md quotes statistics that do not match the results:\n" + "\n".join(bad))
    print(f"text check: {len(items)} quoted statistics match the results")


def fill_tables(md: str, t: dict) -> str:
    used = set()

    def sub(m):
        used.add(m[1])
        return f"<!-- table: {m[1]} -->\n\n{t[m[1]]}\n\n<!-- /table -->"
    md = re.sub(r"<!-- table: (\w+) -->.*?<!-- /table -->", sub, md, flags=re.S)
    if used != set(t):
        sys.exit(f"tables not used in report.md: {sorted(set(t) - used)}")
    return md


# ---------- PDF ----------
TEMPLATE = r"""
#set document(title: "UniPath Vietnam: final report", author: "DATA2010 Group 6")
#set page(paper: "a4", margin: 2.5cm, numbering: "1", number-align: center)
#set text(font: ("Times New Roman", "Liberation Serif"), size: 12pt, lang: "en")
#set par(justify: true, leading: 0.58em, spacing: 0.95em)
#set list(spacing: 0.55em, indent: 0.4em)
#set enum(spacing: 0.55em, indent: 0.4em)
#show heading: set block(sticky: true)
#show heading.where(level: 1): it => block(width: 100%, below: 0.75cm, inset: (x: 0.8cm),
  align(center, { set par(justify: false, leading: 0.5em); text(20pt, hyphenate: false, it.body) }))
#show heading.where(level: 2): it => block(above: 1.3em, below: 0.75em,
  width: 100%, stroke: (bottom: 0.7pt + rgb("#1F4E79")), inset: (bottom: 4pt),
  text(14pt, fill: rgb("#1F4E79"), it.body))
#show heading.where(level: 3): it => block(above: 1.15em, below: 0.65em, text(12pt, fill: rgb("#1F4E79"), it.body))
#show raw: set text(font: "DejaVu Sans Mono", size: 9.6pt)
#show raw.where(block: true): it => block(breakable: false, width: 100%, fill: luma(245), inset: 5pt, radius: 2pt,
  { set text(size: 8.6pt); set par(leading: 0.45em, justify: false); it })
#show link: set text(fill: rgb("#0B4F8A"))
#set table(stroke: none, inset: (x: 5pt, y: 3.4pt))
#show table: it => { set text(size: 10pt); set par(justify: false, leading: 0.4em)
  align(center, block(breakable: false, stroke: (top: 0.8pt, bottom: 0.8pt), it)) }
#show table.cell.where(y: 0): set text(weight: "bold")
#let horizontalrule = line(length: 100%, stroke: 0.5pt)
#let caption(body) = block(sticky: true, above: 0.85em, below: 0.4em, { set text(size: 10.5pt); body })
#let figcaption(body) = block(above: 0.3em, below: 0.9em, { set text(size: 10.5pt); body })
"""


def lua_filter() -> str:
    return r"""
local function typ(s) return pandoc.RawBlock('typst', s) end
function RawBlock(b)
  if b.format:match('html') then
    if b.text:match('pagebreak') then return typ('#pagebreak(weak: true)') end
    if b.text:match('title%-start') then return typ('#align(center)[\n#set par(spacing: 1.35em, leading: 0.6em)') end
    if b.text:match('title%-end') then return typ(']\n#v(1fr)') end
    if b.text:match('box%-start') then return typ('#block(width: 100%, inset: (top: 9pt), stroke: (top: 0.6pt + rgb("#1F4E79")))[') end
    if b.text:match('box%-end') then return typ(']') end
    if b.text:match('end%-main') then return typ('#context [#metadata(here().page()) <endmain>]') end
    if b.text:match('end%-report') then return typ('#context [#metadata(here().page()) <endreport>]') end
    return {}
  end
end
function Table(t)
  -- cover: the member list (header "Group 6") is set as two bold columns without rules
  local tab = pandoc.utils.to_simple_table(t)
  if pandoc.utils.stringify(tab.headers[1] or '') ~= 'Group 6' then return end
  local out = {'#strong[Group 6]\n\n#grid(columns: 2, column-gutter: 1.6cm, row-gutter: 0.65em, align: left'}
  for _, row in ipairs(tab.rows) do
    out[#out + 1] = ', [*' .. pandoc.utils.stringify(row[1]) .. '*], [*Student ID: ' .. pandoc.utils.stringify(row[2]) .. '*]'
  end
  return typ(table.concat(out) .. ')')
end
function Para(p)
  local first = p.content[1]
  if #p.content == 1 and first.t == 'Image' and first.src:match('logo') then
    return typ('#block(above: 0.6cm, below: 0.6cm, image("' .. first.src .. '", width: 3.6cm, alt: "VinUniversity logo"))')
  end
  if #p.content == 1 and first.t == 'Image' then
    return typ('#block(sticky: true, above: 0.8em, below: 0.3em, image("' .. first.src ..
               '", width: 100%, alt: "' .. pandoc.utils.stringify(first.caption):gsub('"', "'") .. '"))')
  end
  if first.t == 'Strong' then
    local s = pandoc.utils.stringify(first)
    if s:match('^Table ') then return {typ('#caption['), p, typ(']')} end
    if s:match('^Figure ') then return {typ('#figcaption['), p, typ(']')} end
  end
end
"""


def build_pdf(md: str):
    flt = REPORTS / "_filter.lua"
    src = REPORTS / "_report.typ"
    try:
        flt.write_text(lua_filter(), encoding="utf-8")
        body = pypandoc.convert_text(md, "typst", format="gfm+tex_math_dollars+smart",
                                     extra_args=["--wrap=none", f"--lua-filter={flt}"])
        src.write_text(TEMPLATE + body, encoding="utf-8")
        typst.compile(str(src), output=str(PDF))
        page = lambda label: int(typst.query(str(src), f"<{label}>", field="value", one=True))
        main, total = page("endmain"), page("endreport")
    finally:
        for f in (flt, src):
            if f.exists():
                f.unlink()
    print(f"report.pdf: {total} pages, main report {main} pages (limit {MAX_MAIN_PAGES})")
    if main > MAX_MAIN_PAGES:
        sys.exit("The main report is over the page limit.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--fast", action="store_true", help="skip the analysis scripts")
    if not ap.parse_args().fast:
        for s in SCRIPTS:
            print(f"running src/{s}", flush=True)
            subprocess.run([sys.executable, str(ROOT / "src" / s)], cwd=ROOT, check=True,
                           stdout=subprocess.DEVNULL)
    d = Data()
    md = fill_tables(MD.read_text(encoding="utf-8"), tables(d))
    check_text(d, md)
    MD.write_text(md, encoding="utf-8", newline="\n")
    figures(d)
    build_pdf(md)


if __name__ == "__main__":
    main()
