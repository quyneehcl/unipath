"""Clean the raw cutoff table (tab "Tổng hợp") into one tidy CSV.

Usage:
    python src/clean_cutoffs.py [INPUT] [--out OUT]

INPUT is the .xlsx downloaded from Google Sheets (preferred: the real
source URLs are recovered from the cell hyperlinks) or the exported
cutoffs_raw.csv (fallback: source_url stays as the "Link" placeholder).
"""
from __future__ import annotations

import argparse

import re
import sys
import unicodedata
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_XLSX = ROOT / "data" / "cutoffs" / "cutoffs_raw.xlsx"
DEFAULT_CSV = ROOT / "data" / "cutoffs" / "cutoffs_raw.csv"
DEFAULT_OUT = ROOT / "data" / "processed" / "cutoffs_clean.csv"

SHEET = "Tổng hợp"
YEARS = list(range(2021, 2027))
N_PROGRAMS = 36

# ---------------------------------------------------------------------------
# 2. program_id: (university, program_name) -> stable id. Hand-written on
#    purpose; program_code is NOT stable across years for 6 programs.
# ---------------------------------------------------------------------------
PROGRAM_ID = {
    ("ĐH Bách khoa Hà Nội", "Kỹ thuật điện"): "BKHN_EE1",
    ("ĐH Bách khoa Hà Nội", "Kỹ thuật cơ khí"): "BKHN_ME2",
    ("ĐH Bách khoa Hà Nội", "Điện tử – Viễn thông"): "BKHN_ET1",
    ("ĐH SP Kỹ thuật TP.HCM", "CNKT điện – điện tử (đại trà)"): "SPKT_7510301",
    ("ĐH SP Kỹ thuật TP.HCM", "CNKT cơ khí (đại trà)"): "SPKT_7510201",
    ("ĐH SP Kỹ thuật TP.HCM", "CNKT điện tử – viễn thông (đại trà)"): "SPKT_7510302",
    ("ĐH Công nghệ – ĐHQGHN (UET)", "Công nghệ thông tin"): "UET_CN1",
    ("ĐH Công nghệ – ĐHQGHN (UET)", "Kỹ thuật máy tính"): "UET_CN2",
    ("ĐH Công nghệ – ĐHQGHN (UET)", "Khoa học máy tính"): "UET_CN8",
    ("ĐH KHTN – ĐHQG-HCM (HCMUS)", "Nhóm ngành Máy tính và CNTT"): "HCMUS_7480201_NN",
    ("ĐH KHTN – ĐHQG-HCM (HCMUS)", "Khoa học máy tính (Tiên tiến)"): "HCMUS_7480101_TT",
    ("ĐH KHTN – ĐHQG-HCM (HCMUS)", "Công nghệ thông tin (CLC/TCTA)"): "HCMUS_7480201_CLC",
    ("ĐH Kinh tế Quốc dân", "Quản trị kinh doanh"): "NEU_7340101",
    ("ĐH Kinh tế Quốc dân", "Marketing"): "NEU_7340115",
    ("ĐH Kinh tế Quốc dân", "Kế toán"): "NEU_7340301",
    ("ĐH Tài chính – Marketing (UFM)", "Quản trị kinh doanh CLC"): "UFM_7340101",
    ("ĐH Tài chính – Marketing (UFM)", "Marketing CLC"): "UFM_7340115",
    ("ĐH Tài chính – Marketing (UFM)", "Kế toán CLC"): "UFM_7340301",
    ("ĐH Mở TP.HCM", "Ngôn ngữ Anh"): "OU_7220201",
    ("ĐH Mở TP.HCM", "Ngôn ngữ Trung Quốc"): "OU_7220204",
    ("ĐH Mở TP.HCM", "Ngôn ngữ Nhật"): "OU_7220209",
    ("ĐH Y Hà Nội", "Y khoa"): "HMU_7720101",
    ("ĐH Y Hà Nội", "Răng hàm mặt"): "HMU_7720501",
    ("ĐH Y Hà Nội", "Điều dưỡng"): "HMU_7720301",
    ("ĐH Y Dược TP.HCM", "Y khoa"): "UMP_7720101",
    ("ĐH Y Dược TP.HCM", "Răng hàm mặt"): "UMP_7720501",
    ("ĐH Y Dược TP.HCM", "Điều dưỡng"): "UMP_7720301",
    ("ĐH Sư phạm Hà Nội", "Sư phạm Toán"): "HNUE_7140209",
    ("ĐH Sư phạm Hà Nội", "Sư phạm Ngữ văn"): "HNUE_7140217",
    ("ĐH Sư phạm Hà Nội", "Sư phạm Tiếng Anh"): "HNUE_7140231",
    ("ĐH Sư phạm TP.HCM", "Sư phạm Toán"): "HCMUE_7140209",
    ("ĐH Sư phạm TP.HCM", "Sư phạm Ngữ văn"): "HCMUE_7140217",
    ("ĐH Sư phạm TP.HCM", "Sư phạm Tiếng Anh"): "HCMUE_7140231",
    ("ĐH Ngoại ngữ – ĐHQGHN", "Ngôn ngữ Anh"): "ULIS_7220201",
    ("ĐH Ngoại ngữ – ĐHQGHN", "Ngôn ngữ Trung Quốc"): "ULIS_7220204",
    ("ĐH Ngoại ngữ – ĐHQGHN", "Ngôn ngữ Nhật"): "ULIS_7220209",
}

# ---------------------------------------------------------------------------
# 4. Subject symbols and combo -> subjects (used when formula is blank:
#    plain sum of the 3 subjects).
#    T Toán, V Văn, A Anh, L Lý, H Hóa, S Sinh, Su Sử, D Địa, Tr Trung,
#    N Nhật, Ti Tin, KHXH, KHTN, NN = any foreign language (D02/D03).
# ---------------------------------------------------------------------------
SYMBOLS = {"T", "V", "A", "L", "H", "S", "Su", "D", "Tr", "N", "Ti",
           "KHXH", "KHTN", "NN"}

COMBO_SUBJECTS = {
    "A00": ("T", "L", "H"), "A01": ("T", "L", "A"),
    "B00": ("T", "H", "S"), "B03": ("T", "S", "V"), "B08": ("T", "S", "A"),
    "C00": ("V", "Su", "D"), "C01": ("V", "T", "L"), "C02": ("V", "T", "H"),
    "D01": ("V", "T", "A"), "D02": ("V", "T", "NN"), "D03": ("V", "T", "NN"),
    "D04": ("V", "T", "Tr"), "D06": ("V", "T", "N"),
    "D07": ("T", "H", "A"), "D08": ("T", "S", "A"),
    "D14": ("V", "Su", "A"), "D15": ("V", "D", "A"),
    "D23": ("T", "H", "N"), "D25": ("T", "H", "Tr"),
    "D28": ("T", "L", "N"), "D30": ("T", "L", "Tr"),
    "D33": ("T", "S", "N"), "D35": ("T", "S", "Tr"),
    "D43": ("V", "D", "N"), "D45": ("V", "D", "Tr"),
    "D63": ("V", "Su", "N"), "D65": ("V", "Su", "Tr"),
    "D78": ("V", "KHXH", "A"), "D81": ("V", "KHXH", "N"),
    "D83": ("V", "KHXH", "Tr"),
    "D90": ("T", "KHTN", "A"), "D96": ("T", "KHXH", "A"),
    "X02": ("T", "V", "Ti"), "X06": ("T", "L", "Ti"), "X26": ("T", "A", "Ti"),
}

TOKEN_RE = re.compile(r"[A-Za-z]+")
SAFE_EXPR_RE = re.compile(r"^[A-Za-z0-9+\-*/().\s]+$")
OFFSET_RE = re.compile(r"^([+-]?\d+(?:[.,]\d+)?)\s*so với\s*([A-Z]\d{2})$")

# 7. Special rows
COMPOSITE_2026_UNIS = {"ĐH KHTN – ĐHQG-HCM (HCMUS)", "ĐH SP Kỹ thuật TP.HCM"}
JUMP_THRESHOLD = 2.5  # |cutoff_30 change| vs previous year worth verifying

# Main columns follow the agreed table in "Tổng quan" (decision 23/11);
# extra helper columns come after them.
OUT_COLUMNS = [
    "year", "program_id", "university", "program_name", "field",
    "combo_main", "combos", "cutoff", "scale", "cutoff_30",
    "formula", "formula_change", "flag_cert", "combo_offset",
    # extras
    "program_code", "row_type", "cutoff_jump", "formula_change_any", "flag_nn",
    "source_url", "note",
]


# ---------------------------------------------------------------------------
# 1. Read
# ---------------------------------------------------------------------------
def _clean_text(v):
    if isinstance(v, str):
        v = unicodedata.normalize("NFC", v).strip()
        return v if v else pd.NA
    return v


def _xlsx_hyperlinks(path: Path, col_name: str = "source_url"):
    """Return ({excel_row: url}, {excel_row: (year, program_code)}).

    data_only=True is required: "Tổng hợp" is a FILTER formula, so with
    data_only=False every cell (header included) is formula text and the
    header lookup fails. Hyperlink objects survive in both modes.
    The second dict is used to verify pandas/openpyxl row alignment.
    """
    from openpyxl import load_workbook

    ws = load_workbook(path, data_only=True)[SHEET]
    header = [c.value for c in ws[1]]
    if col_name not in header:
        return {}, {}
    url_col = header.index(col_name)
    year_col, code_col = header.index("year"), header.index("program_code")
    links, keys = {}, {}
    for row in ws.iter_rows(min_row=2):
        r = row[0].row
        keys[r] = (row[year_col].value, row[code_col].value)
        cell = row[url_col]
        if cell.hyperlink is not None and cell.hyperlink.target:
            links[r] = cell.hyperlink.target.strip()
    return links, keys


def read_raw(path: Path) -> pd.DataFrame:
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        df = pd.read_excel(path, sheet_name=SHEET, dtype={"program_code": str})
        df["_xlrow"] = df.index + 2  # header is row 1
        links, keys = _xlsx_hyperlinks(path)
        # Guard the index+2 assumption: pandas row i must be sheet row i+2.
        def _k(v):
            if v is None or (not isinstance(v, str) and pd.isna(v)):
                return ""
            if isinstance(v, float) and v.is_integer():
                v = int(v)
            return str(v).strip()

        for r, y, c in zip(df["_xlrow"], df["year"], df["program_code"]):
            ky, kc = keys.get(r, (None, None))
            assert (_k(y), _k(c)) == (_k(ky), _k(kc)), \
                f"pandas/openpyxl row misalignment at sheet row {r}: {(y, c)} vs {(ky, kc)}"
        if links:
            df["source_url"] = [links.get(r, u) for r, u in zip(df["_xlrow"], df["source_url"])]
        else:
            print("WARN: no hyperlinks found in source_url column", file=sys.stderr)
    else:
        print("WARN: reading CSV; source_url hyperlinks cannot be recovered", file=sys.stderr)
        df = pd.read_csv(path, dtype={"program_code": str}, encoding="utf-8-sig")

    df = df.loc[:, ~df.columns.astype(str).str.startswith("Unnamed")]
    df = df.drop(columns="_xlrow", errors="ignore")
    df = df.apply(lambda s: s.map(_clean_text))
    df = df.dropna(how="all").reset_index(drop=True)

    df["year"] = df["year"].astype(int)
    df["scale"] = df["scale"].astype(int)
    df["flag_cert"] = df["flag_cert"].astype(int)
    df["cutoff"] = pd.to_numeric(df["cutoff"], errors="raise")
    df["program_code"] = df["program_code"].astype(str)

    assert df["cutoff"].notna().all(), "blank cutoff found"
    progs = df.groupby(["university", "program_name"])["year"].agg(set)
    assert len(progs) == N_PROGRAMS, f"expected {N_PROGRAMS} programs, got {len(progs)}"
    missing = {k: sorted(set(YEARS) - v) for k, v in progs.items() if v != set(YEARS)}
    assert not missing, f"programs missing years: {missing}"
    return df


# ---------------------------------------------------------------------------
# 4. Formula helpers
# ---------------------------------------------------------------------------
def parse_formula(text) -> dict[str, str]:
    """'A00: (2*T+L+H)*3/4; \\nA01: ...' -> {'A00': '(2*T+L+H)*3/4', ...}"""
    if text is None or pd.isna(text):
        return {}
    out = {}
    for part in str(text).split(";"):
        part = part.strip()
        if not part:
            continue
        combo, sep, expr = part.partition(":")
        if not sep:
            raise ValueError(f"formula part without ':' -> {part!r}")
        out[combo.strip()] = re.sub(r"\s+", "", expr)
    return out


def default_expr(combo: str) -> str | None:
    subj = COMBO_SUBJECTS.get(combo)
    return "+".join(subj) if subj else None


def eval_expr(expr: str, values: dict[str, float]) -> float:
    if not SAFE_EXPR_RE.match(expr):
        raise ValueError(f"unsafe expression: {expr!r}")
    unknown = set(TOKEN_RE.findall(expr)) - SYMBOLS
    if unknown:
        raise ValueError(f"unknown symbols {unknown} in {expr!r}")
    return eval(expr, {"__builtins__": {}}, values)  # noqa: S307 (whitelisted above)


def coefficients(expr: str | None):
    """Linear coefficients of an expression -> hashable signature.

    Used for formula_change so 'T+L+H', 'T + L + H' and 'L+T+H' compare equal.
    """
    if expr is None:
        return None
    zero = {s: 0 for s in SYMBOLS}
    base = eval_expr(expr, zero)
    coefs = {}
    for s in SYMBOLS:
        c = eval_expr(expr, {**zero, s: 1}) - base
        if abs(c) > 1e-12:
            coefs[s] = round(c, 9)
    return tuple(sorted(coefs.items())), round(base, 9)


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------
def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    issues: list[str] = []
    df = df.copy()
    df["_order"] = range(len(df))

    # 2. program_id
    keys = list(zip(df["university"], df["program_name"]))
    unmapped = sorted(set(keys) - PROGRAM_ID.keys())
    assert not unmapped, f"no program_id for: {unmapped}"
    df["program_id"] = [PROGRAM_ID[k] for k in keys]
    yrs = df.groupby("program_id")["year"].agg(set)
    assert len(yrs) == N_PROGRAMS and all(v == set(YEARS) for v in yrs), \
        f"program_id year coverage broken: { {k: sorted(v) for k, v in yrs.items() if v != set(YEARS)} }"

    # 3. combos
    combo_lists = [[c.strip() for c in str(s).split(";") if c.strip()] for s in df["combo"]]
    df["combo_main"] = [c[0] for c in combo_lists]
    df["combos"] = ["|".join(c) for c in combo_lists]
    n_rows = df.groupby(["program_id", "year"])["year"].transform("size")
    df["row_type"] = (n_rows > 1).map({True: "per_combo", False: "shared"})

    # 4. formula
    fdicts, mains, nn_flags = [], [], []
    for i, (combos, raw, scale) in enumerate(zip(combo_lists, df["formula"], df["scale"])):
        where = f"{df.at[i, 'program_id']} {df.at[i, 'year']} [{'; '.join(combos)}]"
        explicit = parse_formula(raw)
        if explicit:
            fd = explicit
            missing = [c for c in combos if c not in fd]
            extra = [c for c in fd if c not in combos]
            if missing or extra:
                issues.append(f"formula/combos mismatch {where}: missing={missing} extra={extra}")
        else:
            fd = {}
            for c in combos:
                e = default_expr(c)
                if e is None:
                    issues.append(f"no subject lookup for combo {c} ({where}); formula left empty")
                else:
                    fd[c] = e
        for c, e in fd.items():
            total = eval_expr(e, {s: 10 for s in SYMBOLS})
            assert abs(total - scale) < 1e-9, \
                f"scale check failed {where} {c}: {e} -> {total} != {scale}"
        uses_nn = any("NN" in TOKEN_RE.findall(e) for e in fd.values())
        if uses_nn:
            issues.append(f"NN used in {where}: step 3 must map combo -> language code (D02 N2, D03 N3) and filter on ma_nn (decision 23/11)")
        fdicts.append(fd)
        mains.append(fd.get(combos[0]))
        nn_flags.append(int(uses_nn))
    df["_formula_main"] = mains
    # one `formula` column in sheet syntax, every combo spelled out
    # (blank formula in the sheet -> default 3-subject sum filled in)
    df["formula"] = ["; ".join(f"{c}: {e}" for c, e in fd.items()) or pd.NA for fd in fdicts]
    df["flag_nn"] = nn_flags

    # 5. 30-point scale
    df["cutoff_30"] = (df["cutoff"] * 30 / df["scale"]).round(4)

    # 6. formula_change: main combo of one reference row per program-year
    #    (first row in sheet order; head(1) keeps the whole row together,
    #    unlike first() which picks the first non-null per column).
    #    formula_change_any: the full set of {combo: formula} across all rows
    #    of the program-year changed (combo added/dropped or any weight changed).
    df["_fdict"] = fdicts
    ref = (df.sort_values("_order").groupby(["program_id", "year"]).head(1)
             .sort_values(["program_id", "year"]).copy())
    ref["_sig"] = [(mc, coefficients(e), sc) for mc, e, sc
                   in zip(ref["combo_main"], ref["_formula_main"], ref["scale"])]

    def _all_sig(g):
        merged = {}
        for fd, combos in zip(g["_fdict"], g["combos"]):
            for c in combos.split("|"):
                merged[c] = coefficients(fd.get(c))
        return (tuple(sorted(merged.items())), tuple(sorted(set(g["scale"]))))

    all_sig = {k: _all_sig(g) for k, g in df.groupby(["program_id", "year"])}
    ref["_sig_all"] = [all_sig[(p, y)] for p, y in zip(ref["program_id"], ref["year"])]

    for sig, col in (("_sig", "formula_change"), ("_sig_all", "formula_change_any")):
        prev = ref.groupby("program_id")[sig].shift()
        ref[col] = [0 if not isinstance(p, tuple) else int(p != s)
                    for p, s in zip(prev, ref[sig])]
    df = df.merge(ref[["program_id", "year", "formula_change", "formula_change_any"]],
                  on=["program_id", "year"])

    #   combo_offset: kept as written in the sheet ("+0.98 so với A00"); only validated here
    for raw in df["combo_offset"].dropna():
        if not OFFSET_RE.match(str(raw)):
            issues.append(f"unparsed combo_offset: {raw!r}")

    # 5. year-on-year jump of the reference row's cutoff_30 (per program-year)
    ref_cut = (df.sort_values("_order").groupby(["program_id", "year"]).head(1)
                 .sort_values(["program_id", "year"])[["program_id", "year", "cutoff_30"]])
    ref_cut["cutoff_jump"] = ref_cut.groupby("program_id")["cutoff_30"].diff().round(4)
    df = df.merge(ref_cut[["program_id", "year", "cutoff_jump"]], on=["program_id", "year"])

    # 8. order
    df = df.sort_values(["program_id", "year", "_order"]).reset_index(drop=True)
    return df[OUT_COLUMNS], issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", nargs="?", type=Path,
                    default=DEFAULT_XLSX if DEFAULT_XLSX.exists() else DEFAULT_CSV)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--report", type=Path, default=ROOT / "reports" / "check_cutoffs.csv")
    args = ap.parse_args(argv)

    raw = read_raw(args.input)
    out, issues = clean(raw)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.out, index=False, encoding="utf-8-sig")

    print(f"read  {args.input}  ({len(raw)} rows)")
    print(f"wrote {args.out}  ({len(out)} rows, {out['program_id'].nunique()} programs)")
    print(f"row_type: {out['row_type'].value_counts().to_dict()}")
    py = out.drop_duplicates(["program_id", "year"])
    print(f"formula_change=1: {int(py['formula_change'].sum())} program-years "
          f"(any combo: {int(py['formula_change_any'].sum())})")
    print(f"flag_nn: {int(out['flag_nn'].sum())} rows")
    report = build_report(out, issues)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report.to_csv(args.report, index=False, encoding="utf-8-sig")
    jumps = report[report["check"] == "cutoff_jump"]
    print(f"jumps >= {JUMP_THRESHOLD}: {len(jumps)} program-years "
          f"({int((jumps['explained_by'] == '').sum())} with no flag explaining them)")
    print(f"report: {args.report}")
    if issues:
        print(f"\n{len(issues)} issue(s) to review:")
        for msg in issues:
            print("  -", msg)


# Manual review of the jumps no flag explains (Minh Trí, 20/12/2026): both cutoffs of each jump
# checked against the source pages linked in the sheet (or the official page where one was found).
# status: verified = both values confirmed; partly verified = one value could not be confirmed.
JUMP_REVIEW = {
    ("BKHN_EE1", 2022): ("verified",
        "2021 26.50 (huongnghiepviet) and 2022 23.05 (ts.hust.edu.vn, official: code EE1y, A00/A01, THPT) "
        "both match; no scale or method change"),
    ("BKHN_EE1", 2023): ("verified",
        "2022 23.05 (ts.hust.edu.vn, official) and 2023 25.55 (xaydungchinhsach) both match"),
    ("OU_7220209", 2022): ("partly verified",
        "2022 23.20 matches thongtintuyensinh; 2021 25.9 not readable (vietnamnet table is an image). "
        "Both years use the weighted formula (Ngoại ngữ x2, scaled to 30), so not a scale change"),
    ("OU_7220209", 2024): ("verified",
        "2023 23.30 (thongtintuyensinh) and 2024 20.00 (ou.edu.vn, official) both match; same code and "
        "method, no reason published"),
    ("SPKT_7510301", 2022): ("partly verified",
        "2021 A00 26.00 matches thitotnghiepthpt (7510301D, hệ đại trà). 2022 23.25 not found: the sheet's "
        "2022 link is a 2023 article without this program, and other sites tried show no 2022 value. "
        "Needs a 2022 source. Also: code changes from 7510301D to 7510301V in 2024 (sheet)"),
    ("UMP_7720301", 2022): ("verified",
        "UMP đề án 2023 (official PDF, p. 3): 2021 24.10, 2022 20.3, both match; Hộ sinh fell "
        "23.25 -> 19.05 the same year, so the drop is school-wide"),
    ("UMP_7720301", 2023): ("verified",
        "2022 20.3 (UMP đề án 2023) and 2023 23.15 (UMP thông tin tuyển sinh 2025, official PDF, "
        "p. 20) both match"),
}


def build_report(out: pd.DataFrame, issues: list[str]) -> pd.DataFrame:
    """reports/check_cutoffs.csv: large year-on-year jumps + script issues.

    `status` / `review` come from JUMP_REVIEW for the jumps that were checked by hand; the rest are
    blank (jumps explained by a flag, script issues).
    """
    py = out.drop_duplicates(["program_id", "year"]).sort_values(["program_id", "year"]).copy()
    py["prev_cutoff_30"] = py["cutoff_30"] - py["cutoff_jump"]
    big = py[py["cutoff_jump"].abs() >= JUMP_THRESHOLD]
    rows = []
    for r in big.itertuples():
        # composite 2026 rows are filtered in code, not flagged by a column (decision 17/11)
        composite = r.year == 2026 and r.university in COMPOSITE_2026_UNIS
        why = [name for name, hit in (("formula_change_any", r.formula_change_any),
                                      ("composite_2026", composite)) if hit]
        rows.append({"check": "cutoff_jump", "program_id": r.program_id, "year": r.year,
                     "value": r.cutoff_jump,
                     "detail": f"{r.prev_cutoff_30:.2f} -> {r.cutoff_30:.2f}",
                     "explained_by": ", ".join(why),
                     "note": r.note if isinstance(r.note, str) else "",
                     "status": JUMP_REVIEW.get((r.program_id, r.year), ("", ""))[0],
                     "review": JUMP_REVIEW.get((r.program_id, r.year), ("", ""))[1]})
    unreviewed = [(r["program_id"], r["year"]) for r in rows
                  if not r["explained_by"] and not r["status"]]
    assert not unreviewed, f"unexplained jumps with no review: {unreviewed}"
    for msg in issues:
        rows.append({"check": "script_issue", "program_id": "", "year": "", "value": "",
                     "detail": msg, "explained_by": "", "note": "", "status": "", "review": ""})
    return pd.DataFrame(rows, columns=["check", "program_id", "year", "value", "detail",
                                       "explained_by", "note", "status", "review"])


if __name__ == "__main__":
    main()
