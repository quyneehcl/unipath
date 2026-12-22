"""Bước 2 – Làm sạch và kiểm chứng điểm thi THPT 2021–2026.

Usage:
    python src/clean_scores.py [--raw DIR] [--out DIR] [--report CSV] [--moet CSV]

Outputs:
    data/raw/scores_<year>.parquet   one file per year, no SBD (git-ignored)
    reports/check_scores.csv         long table of every check (aggregates only)

Tasks (sheet 2b):
    1 load      2 rename to formula symbols     3 error checks
    4 candidates without English                5 compare with MOET figures
    6 drop identifiers                          7 export
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "diemthi21-26raw"
OUT_DIR = ROOT / "data" / "raw"
REPORT = ROOT / "reports" / "check_scores.csv"
MOET_REF = ROOT / "data" / "reference" / "moet_stats.csv"
SEED = 2010

# ---------------------------------------------------------------------------
# 1. Files: explicit table, not parsed from names
# ---------------------------------------------------------------------------
FILES = [
    # file as named in github.com/sdgedfegw/du-lieu-diem-thi, year, round, programme,
    # expected raw row count (checked on load; matches reports/check_scores.csv rows_raw)
    ("du_lieu_diem_thi_2021.csv",           2021, "main",   2006,   987_704),
    ("du_lieu_diem_thi_2021_dot_2.csv",     2021, "dot2",   2006,    12_086),
    ("du_lieu_diem_thi_2022.csv",           2022, "main",   2006,   995_441),
    ("du_lieu_diem_thi_2023.csv",           2023, "main",   2006, 1_022_060),
    ("du_lieu_diem_thi_2024.csv",           2024, "main",   2006, 1_061_605),
    ("du-lieu-diem-thi-2025-ct2018.csv",    2025, "main",   2018, 1_131_136),
    ("du-lieu-diem-thi-2025-ct2006.csv",    2025, "ct2006", 2006,    22_090),
    ("du_lieu_diem_thi_2026.csv",           2026, "main",   2018, 1_208_863),
]
# Older local copies used .txt names (same content); they are still accepted.
LEGACY_NAMES = {
    "du_lieu_diem_thi_2026.csv": ("du_lieu_diem_thi_2026 (2).txt",),
}


def raw_path(raw_dir: Path, name: str) -> Path:
    """The source repo's file name, or the .txt name of an older local download."""
    candidates = [name, name.replace(".csv", ".txt"), *LEGACY_NAMES.get(name, ())]
    for candidate in candidates:
        if (raw_dir / candidate).exists():
            return raw_dir / candidate
    raise FileNotFoundError(
        f"{raw_dir / name} not found. Download it from "
        "https://github.com/sdgedfegw/du-lieu-diem-thi (see README, 'Raw exam scores')."
    )

# ---------------------------------------------------------------------------
# 2. Raw column -> formula symbol (same symbols as cutoffs_clean.csv)
#    NgoaiNgu is split by language code afterwards: N1->A, N4->Tr, N6->N.
# ---------------------------------------------------------------------------
RENAME = {
    "Toan": "T", "NguVan": "V", "VatLy": "L", "HoaHoc": "H", "SinhHoc": "S",
    "LichSu": "Su", "DiaLy": "D", "GDCD": "GDCD", "KinhTePhapLuat": "KTPL",
    "TinHoc": "Ti", "CongNgheCongNghiep": "CNCN", "CongNgheNongNghiep": "CNNN",
    "NgoaiNgu": "NN",
}
RAW_SUBJECTS = list(RENAME)
FL_SPLIT = {"N1": "A", "N4": "Tr", "N6": "N"}  # other codes -> NN_khac
LANG_NAME = {"N1": "Anh", "N2": "Nga", "N3": "Pháp", "N4": "Trung",
             "N5": "Đức", "N6": "Nhật", "N7": "Hàn"}

# Original derived block totals, recomputed only to cross-check the raw data
KHOI = {
    "KhoiA": ("Toan", "VatLy", "HoaHoc"), "KhoiA1": ("Toan", "VatLy", "NgoaiNgu"),
    "KhoiB": ("Toan", "HoaHoc", "SinhHoc"), "KhoiC": ("NguVan", "LichSu", "DiaLy"),
    "KhoiD": ("Toan", "NguVan", "NgoaiNgu"), "KhoiA02": ("Toan", "VatLy", "SinhHoc"),
    "KhoiC01": ("NguVan", "Toan", "VatLy"), "KhoiD07": ("Toan", "HoaHoc", "NgoaiNgu"),
}

# Score step per subject and exam format (points per smallest increment)
STEP = {
    2006: {"T": 0.2, "NN": 0.2, "V": 0.25, "L": 0.25, "H": 0.25, "S": 0.25,
           "Su": 0.25, "D": 0.25, "GDCD": 0.25},
    2018: {"T": 0.05, "NN": 0.25, "V": 0.25, "L": 0.05, "H": 0.05, "S": 0.05,
           "Su": 0.05, "D": 0.05, "KTPL": 0.05, "Ti": 0.05, "CNCN": 0.05, "CNNN": 0.05},
}

OUT_SUBJECTS = ["T", "V", "L", "H", "S", "Su", "D", "GDCD", "KTPL", "Ti",
                "CNCN", "CNNN", "A", "Tr", "N", "NN_khac"]
# Combined tests, computed from their parts (decision 17/11): only years <= 2024,
# a candidate missing any part gets NaN. Not counted in n_mon.
COMBINED = {"KHXH": ("Su", "D", "GDCD"), "KHTN": ("L", "H", "S")}
COMBINED_LAST_YEAR = 2024
OUT_COLUMNS = (["row_id", "year", "round", "programme", "Tinh"] + OUT_SUBJECTS
               + list(COMBINED)
               + ["ma_nn", "n_mon", "likely_fl_waived",
                  "fl_code_imputed", "score_flag"])


class Report:
    def __init__(self):
        self.rows = []

    def add(self, year, check, value, subject="", expected="", note="", round_=""):
        self.rows.append({"year": year, "round": round_, "check": check,
                          "subject": subject, "value": value,
                          "expected": expected, "note": note})

    def frame(self):
        return pd.DataFrame(self.rows)


def on_grid(x: pd.Series, step: float) -> pd.Series:
    k = x / step
    return np.isclose(k, np.round(k), atol=1e-6)


def on_twelfths(x: pd.Series) -> pd.Series:
    """Văn values like 6.33 / 6.58: x/12 rounded to 2 decimals."""
    return np.isclose(np.round(np.round(x * 12) / 12, 2), x, atol=1e-9)


# ---------------------------------------------------------------------------
# 1 + 3. Load one file and run the raw-level checks
# ---------------------------------------------------------------------------
def load_file(path: Path, year: int, rnd: str, prog: int, rep: Report,
              name: str, expected_rows: int) -> pd.DataFrame:
    d = pd.read_csv(path, encoding="utf-8-sig",
                    dtype={"SBD": str, "Nam": str, "MaMonNgoaiNgu": str})
    # note = canonical source name, so the report does not depend on local file names
    rep.add(year, "rows_raw", len(d), expected=expected_rows, round_=rnd, note=name)
    if len(d) != expected_rows:
        raise AssertionError(
            f"{path.name}: {len(d):,} rows, expected {expected_rows:,}. The raw file differs "
            "from the version used in this project (see README, 'Raw exam scores')."
        )
    subj = [c for c in RAW_SUBJECTS if c in d.columns]

    # identity checks
    assert d["SBD"].str.len().eq(8).all(), f"{path.name}: SBD not 8 chars"
    assert d["SBD"].is_unique, f"{path.name}: duplicate SBD"
    assert (d["Tinh"] == d["SBD"].str[:2].astype(int)).all(), f"{path.name}: Tinh != SBD[:2]"
    s = d[subj]
    assert ((s >= 0) & (s <= 10) | s.isna()).all().all(), f"{path.name}: score outside 0-10"

    # cross-check original derived columns against subject scores, then drop them
    for col, parts in KHOI.items():
        if col in d.columns:
            calc = d[list(parts)].sum(axis=1, min_count=3)
            both = d[col].notna() & calc.notna()
            ok = np.isclose(d.loc[both, col], calc[both], atol=0.005)
            rep.add(year, "khoi_match_rate", round(float(ok.mean()), 6), subject=col,
                    expected=1, round_=rnd,
                    note=f"{int(both.sum())} rows compared; "
                         f"{int((calc.notna() & d[col].isna()).sum())} computable but blank in source")
    # cross-check our KHXH/KHTN rule (mean of 3 parts, 2 dp) against the source columns
    for col, parts in COMBINED.items():
        raw_parts = [k for k, v in RENAME.items() if v in parts]
        if col in d.columns and all(c in d.columns for c in raw_parts):
            calc = d[raw_parts].mean(axis=1, skipna=False).round(2)
            both = d[col].notna() & calc.notna()
            ok = np.isclose(d.loc[both, col], calc[both], atol=0.005)
            rep.add(year, "combined_match_rate", round(float(ok.mean()), 6) if both.any() else "",
                    subject=col, expected=1, round_=rnd,
                    note=f"{int(both.sum())} rows compared; "
                         f"{int((d[col].notna() & calc.isna()).sum())} in source but a part missing; "
                         f"{int((d[col].isna() & calc.notna()).sum())} computable but blank in source")
    if "TongDiem" in d.columns:
        calc = d[subj].sum(axis=1, min_count=1)
        both = d["TongDiem"].notna() & calc.notna()
        ok = np.isclose(d.loc[both, "TongDiem"], calc[both], atol=0.005)
        rep.add(year, "tongdiem_match_rate", round(float(ok.mean()), 6), expected=1,
                round_=rnd, note=f"{int(both.sum())} rows compared")

    # rows with no subject score at all
    empty = d[subj].isna().all(axis=1)
    if empty.any():
        placeholder = empty & d.get("TongDiem", pd.Series(np.nan, index=d.index)).eq(0)
        rep.add(year, "dropped_placeholder_total_0", int(placeholder.sum()), round_=rnd,
                note="no subject score but TongDiem=0.0; provinces "
                     + str(d.loc[placeholder, "Tinh"].value_counts().to_dict()))
        rep.add(year, "dropped_absent_all_sessions", int((empty & ~placeholder).sum()),
                round_=rnd, note="registered, no score in any subject")
    d = d.loc[~empty, ["SBD", "Tinh", "MaMonNgoaiNgu"] + subj].copy()

    d = d.rename(columns={**RENAME, "MaMonNgoaiNgu": "ma_nn"})
    for c in RENAME.values():
        if c not in d.columns:
            d[c] = np.nan
    d.insert(0, "year", year)
    d.insert(1, "round", rnd)
    d.insert(2, "programme", prog)
    return d


# ---------------------------------------------------------------------------
# 3 (cont.) + 4. Score-level checks, foreign language split, waiver flag
# ---------------------------------------------------------------------------
def clean_year(d: pd.DataFrame, year: int, rep: Report) -> pd.DataFrame:
    assert d["SBD"].is_unique, f"{year}: SBD duplicated across files of the same year"
    d["score_flag"] = 0

    # step check per subject and exam format
    for prog, steps in STEP.items():
        m = d["programme"] == prog
        if not m.any():
            continue
        for c, step in steps.items():
            x = d.loc[m, c].dropna()
            if x.empty:
                continue
            good = on_grid(x, step)
            if c == "V":
                # Văn is a hand-marked essay: off-step values are kept, only flagged.
                twelfths = ~good & on_twelfths(x)
                other = ~good & ~twelfths
                rep.add(year, "van_twelfths_kept", int(twelfths.sum()), subject="V",
                        note=f"programme {prog}; multiples of 1/12, kept as valid")
                rep.add(year, "van_irregular_kept_flagged", int(other.sum()), subject="V",
                        note=f"programme {prog}; kept, score_flag=1; values "
                             + str(sorted(x[other].round(2).unique().tolist())[:10]))
                d.loc[x.index[other], "score_flag"] = 1
                continue
            bad_idx = x.index[~good]
            rep.add(year, "off_step_set_nan", len(bad_idx), subject=c, expected=0,
                    note=f"programme {prog}, step {step}; values "
                         + str(sorted(x[~good].round(2).unique().tolist())[:10]))
            d.loc[bad_idx, c] = np.nan
            d.loc[bad_idx, "score_flag"] = 1

    # zeros are real (điểm liệt), only reported
    for c in RENAME.values():
        n0 = int((d[c] == 0).sum())
        if n0:
            rep.add(year, "zero_scores_kept", n0, subject=c, note="điểm liệt, not missing")

    # foreign language code / score consistency
    has_score, has_code = d["NN"].notna(), d["ma_nn"].notna()
    d["fl_code_imputed"] = (has_score & ~has_code).astype("int8")
    rep.add(year, "fl_score_no_code_set_N1", int(d["fl_code_imputed"].sum()), subject="NN",
            note="N1 is ~98% of foreign-language candidates")
    d.loc[has_score & ~has_code, "ma_nn"] = "N1"
    code_no_score = ~has_score & has_code
    rep.add(year, "fl_code_no_score_blanked", int(code_no_score.sum()), subject="NN")
    d.loc[code_no_score, "ma_nn"] = pd.NA

    # split NgoaiNgu by language
    for code, col in FL_SPLIT.items():
        d[col] = d["NN"].where(d["ma_nn"] == code)
    d["NN_khac"] = d["NN"].where(d["ma_nn"].notna() & ~d["ma_nn"].isin(list(FL_SPLIT)))
    d = d.drop(columns="NN")

    # KHXH / KHTN = mean of their 3 parts (2021–2024 only; any part missing -> NaN)
    for col, parts in COMBINED.items():
        if year <= COMBINED_LAST_YEAR:
            d[col] = d[list(parts)].mean(axis=1, skipna=False).round(2)
        else:
            d[col] = np.nan
        rep.add(year, "combined_n", int(d[col].notna().sum()), subject=col,
                note=f"mean of {', '.join(parts)}, 2 dp; only years <= {COMBINED_LAST_YEAR}, "
                     "missing any part -> NaN")

    d["n_mon"] = d[OUT_SUBJECTS].notna().sum(axis=1).astype("int8")
    left_empty = d["n_mon"] == 0
    if left_empty.any():
        rep.add(year, "dropped_empty_after_cleaning", int(left_empty.sum()),
                note="only score was set to NaN by the step check")
        d = d.loc[~left_empty].copy()

    # 4. likely certificate-waived: new format, Toán + Văn + 1 elective, no FL score
    new = d["programme"] == 2018
    waived = new & d["T"].notna() & d["V"].notna() & (d["n_mon"] == 3) & d["ma_nn"].isna()
    d["likely_fl_waived"] = pd.array(np.where(new, waived.astype(int), pd.NA), dtype="Int8")
    return d


def fl_summary(d: pd.DataFrame, year: int, rep: Report):
    n = len(d)
    def pct(k):
        return round(100 * k / n, 2)
    with_a = int(d["A"].notna().sum())
    no_fl = int(d["ma_nn"].isna().sum())
    rep.add(year, "candidates", n, note="after dropping empty rows")
    rep.add(year, "with_english_A", with_a, subject="A", note=f"{pct(with_a)}%")
    rep.add(year, "without_english_A", n - with_a, subject="A", note=f"{pct(n - with_a)}%")
    rep.add(year, "without_any_foreign_language", no_fl, note=f"{pct(no_fl)}%")
    for code, k in d["ma_nn"].value_counts().items():
        if code != "N1":
            rep.add(year, "other_language", int(k), subject=code,
                    note=LANG_NAME.get(code, ""))
    if d["likely_fl_waived"].notna().any():
        w = int(d["likely_fl_waived"].sum())
        base = int(d["likely_fl_waived"].notna().sum())
        rep.add(year, "likely_fl_waived", w,
                note=f"{round(100 * w / base, 2)}% of 2018-programme candidates "
                     "(Toán + Văn + 1 elective, no foreign language)")
    if (d["programme"] == 2006).any():
        rep.add(year, "likely_fl_waived", "", note="not identifiable for 2006-programme "
                "candidates: certificate waivers mixed with GDTX (no foreign language)")
    rep.add(year, "subjects_per_candidate", "",
            note=str(d["n_mon"].value_counts().sort_index().to_dict()))


# ---------------------------------------------------------------------------
# 5. Per-subject stats vs MOET published figures
# ---------------------------------------------------------------------------
SUBJ_STATS = ["T", "V", "L", "H", "S", "Su", "D", "GDCD", "KTPL", "Ti",
              "CNCN", "CNNN", "A", "Tr", "N", "NN_khac"]


def subject_stats(d: pd.DataFrame, year: int) -> pd.DataFrame:
    """scope 'all' = every round; 'main' = main round only (what MOET's
    published figures cover: 2021 đợt 1, 2025 = 2018-programme file)."""
    return pd.concat([_stats(d, year, "all"),
                      _stats(d[d["round"] == "main"], year, "main")], ignore_index=True)


def _stats(d: pd.DataFrame, year: int, scope: str) -> pd.DataFrame:
    rows = []
    for c in SUBJ_STATS:
        x = d[c].dropna()
        if x.empty:
            continue
        rows.append({"year": year, "scope": scope, "subject": c, "n_ours": len(x),
                     "mean_ours": round(float(x.mean()), 3),
                     "median_ours": float(x.median()),
                     "n_le1_ours": int((x <= 1).sum()),
                     "n_10_ours": int((x == 10).sum())})
    return pd.DataFrame(rows)


def compare_moet(stats: pd.DataFrame, moet_path: Path, rep: Report):
    if not moet_path.exists():
        rep.add("", "moet_reference_missing", "", note=str(moet_path))
        return
    ref = pd.read_csv(moet_path, encoding="utf-8-sig")
    m = stats.merge(ref, on=["year", "subject", "scope"], how="inner")
    for r in m.itertuples():
        if pd.notna(r.n_moet):
            diff = r.n_ours - r.n_moet
            rep.add(r.year, "moet_n_diff", int(diff), subject=r.subject, expected=0,
                    round_=r.scope,
                    note=f"ours {r.n_ours} vs MOET {int(r.n_moet)} "
                         f"({100 * diff / r.n_moet:+.3f}%); {r.source}")
        if pd.notna(r.mean_moet):
            rep.add(r.year, "moet_mean_diff", round(r.mean_ours - r.mean_moet, 3),
                    subject=r.subject, expected=0, round_=r.scope,
                    note=f"ours {r.mean_ours} vs MOET {r.mean_moet} (MOET rounded to 2 dp)")


# ---------------------------------------------------------------------------
# 6 + 7. Drop identifiers, export
# ---------------------------------------------------------------------------
def anonymise(d: pd.DataFrame) -> pd.DataFrame:
    d = d.drop(columns=["SBD"]).sample(frac=1, random_state=SEED).reset_index(drop=True)
    d.insert(0, "row_id", np.arange(len(d), dtype="int32"))
    for c in OUT_SUBJECTS + list(COMBINED):
        d[c] = d[c].astype("float32")
    d["Tinh"] = d["Tinh"].astype("int16")
    d["programme"] = d["programme"].astype("int16")
    d["year"] = d["year"].astype("int16")
    d["score_flag"] = d["score_flag"].astype("int8")
    return d[OUT_COLUMNS]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Clean THPT exam scores 2021-2026")
    ap.add_argument("--raw", type=Path, default=RAW_DIR)
    ap.add_argument("--out", type=Path, default=OUT_DIR)
    ap.add_argument("--report", type=Path, default=REPORT)
    ap.add_argument("--moet", type=Path, default=MOET_REF)
    args = ap.parse_args(argv)

    rep = Report()
    stats = []
    args.out.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)

    for year in sorted({f[1] for f in FILES}):
        parts = [load_file(raw_path(args.raw, f), y, r, p, rep, name=f, expected_rows=n)
                 for f, y, r, p, n in FILES if y == year]
        d = clean_year(pd.concat(parts, ignore_index=True), year, rep)
        fl_summary(d, year, rep)
        stats.append(subject_stats(d, year))
        d = anonymise(d)
        out = args.out / f"scores_{year}.parquet"
        d.to_parquet(out, index=False)
        print(f"{year}: {len(d):>9,} candidates -> {out.relative_to(ROOT)}")

    stats = pd.concat(stats, ignore_index=True)
    for r in stats.itertuples():
        rep.add(r.year, "subject_n", r.n_ours, subject=r.subject, round_=r.scope,
                note=f"mean {r.mean_ours}, median {r.median_ours}, "
                     f"<=1: {r.n_le1_ours}, =10: {r.n_10_ours}")
    compare_moet(stats, args.moet, rep)

    rep.frame().to_csv(args.report, index=False, encoding="utf-8-sig")
    print(f"report: {args.report.relative_to(ROOT)} ({len(rep.rows)} rows)")


if __name__ == "__main__":
    main()
