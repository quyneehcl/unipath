"""Bước 3: dựng phân phối điểm và bảng phân vị (Methodology Bước 3, Mục 4.2).

Đầu vào : data/processed/cutoffs_clean.csv, data/raw/scores_<year>.parquet
Đầu ra  : data/processed/percentile_tables.parquet  (year, dist_id, score, n_ge, n_eq, p_upper, N)
          data/processed/dist_map.csv               (year, program_id, combo, dist_id, is_main)
          reports/check_percentiles.csv

Quy ước (đã chốt 23/11):
- Loại round == "ct2006" khỏi phân phối chính (2025).
- Thí sinh thiếu môn của tổ hợp thì loại khỏi tổ hợp đó; không điền thiếu, không cộng ưu tiên.
- NN ở tổ hợp cố định ngoại ngữ lấy theo ma_nn (D02→N2, D03→N3, D04→N4, D06→N6).
- Không lọc theo score_flag (điểm sai bước đã là NaN ở 2b).
- Dòng chính: combo_offset trống; trùng thì lấy dòng đầu theo thứ tự file. is_main chỉ định nghĩa ở đây.
- p_upper = (n_ge - n_eq/2) / N  (mid-rank phần đuôi trên).
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CUTOFFS = ROOT / "data/processed/cutoffs_clean.csv"
RAW_DIR = ROOT / "data/raw"
OUT_TABLES = ROOT / "data/processed/percentile_tables.parquet"
OUT_MAP = ROOT / "data/processed/dist_map.csv"
OUT_CHECK = ROOT / "reports/check_percentiles.csv"
MOET_COMBO = ROOT / "data/reference/moet_combo_stats.csv"
TRAD = {"A00": "T+L+H", "A01": "T+L+A", "B00": "T+H+S", "C00": "V+Su+D", "D01": "T+V+A"}

YEARS = range(2021, 2027)
TOKEN = re.compile(r"[A-Za-z_]+")
NN_BY_COMBO = {"D02": "N2", "D03": "N3", "D04": "N4", "D06": "N6"}
NN_SOURCE = {"N4": "Tr", "N6": "N"}          # N2, N3 (và N5, N7) nằm trong NN_khac
SUBJECTS = {"T", "V", "A", "L", "H", "S", "Su", "D", "Tr", "N", "Ti",
            "CN", "KHXH", "KHTN", "NN", "KTPL", "GDCD"}


# ---------------------------------------------------------------- cutoffs
def parse_formula(formula: str) -> dict[str, str]:
    """'A00: (2*T+L+H)*3/4; A01: ...' -> {'A00': '(2*T+L+H)*3/4', ...}"""
    out = {}
    for part in str(formula).split(";"):
        if not part.strip():
            continue
        combo, expr = part.split(":", 1)
        out[combo.strip()] = re.sub(r"\s+", "", expr)
    return out


def add_is_main_row(c: pd.DataFrame) -> pd.DataFrame:
    c = c.reset_index(drop=True)
    cand = c[c["combo_offset"].isna()]
    main_idx = cand.groupby(["year", "program_id"], sort=False).head(1).index
    c["is_main_row"] = c.index.isin(main_idx)
    return c


def build_dist_map(c: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for r in c.itertuples(index=False):
        for combo, expr in parse_formula(r.formula).items():
            rows.append({
                "year": r.year, "program_id": r.program_id, "combo": combo,
                "dist_id": f"{combo}|{expr}", "expr": expr,
                "is_main": int(r.is_main_row and combo == r.combo_main),
                "is_main_row": bool(r.is_main_row),
                "cutoff": r.cutoff, "scale": r.scale,
            })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- scores
def score(df: pd.DataFrame, combo: str, expr: str) -> pd.Series:
    names = set(TOKEN.findall(expr))
    unknown = names - SUBJECTS - {"max"}
    if unknown:
        raise ValueError(f"{combo}: ký hiệu lạ {unknown} trong '{expr}'")
    d = df
    if "NN" in names:
        code = NN_BY_COMBO[combo]
        d = d[d["ma_nn"] == code]
        d = d.assign(NN=d[NN_SOURCE.get(code, "NN_khac")])
    env = {c: d[c].astype("float64") for c in names if c in d.columns}
    missing = names - set(env) - {"max"}
    if missing:                      # ví dụ KHXH/KHTN từ 2025: không có cột -> rỗng
        return pd.Series(dtype="float64")
    env["max"] = lambda *a: pd.concat(a, axis=1).max(axis=1, skipna=True)
    s = eval(expr, {"__builtins__": {}}, env)
    return s.dropna().round(4)


def table_from_scores(s: pd.Series) -> pd.DataFrame:
    t = s.value_counts().sort_index(ascending=False).rename("n_eq").to_frame()
    t["n_ge"] = t["n_eq"].cumsum()
    n = len(s)
    t["p_upper"] = (t["n_ge"] - t["n_eq"] / 2) / n
    t["N"] = n
    t = t.rename_axis("score").reset_index().sort_values("score")
    return t[["score", "n_ge", "n_eq", "p_upper", "N"]]


# ---------------------------------------------------------------- checks
LANG = {"A", "N", "Tr", "NN"}


def count_fl_waived(df: pd.DataFrame, combo: str, expr: str) -> int | None:
    """Thí sinh đủ các môn khác của tổ hợp, thiếu điểm ngoại ngữ và likely_fl_waived = 1
    (bị loại khỏi phân phối, Methodology 2.2). None nếu tổ hợp không có ngoại ngữ."""
    names = set(TOKEN.findall(expr)) - {"max"}
    lang = names & LANG
    if not lang:
        return None
    others = [c for c in names - LANG if c in df.columns]
    if len(others) < len(names - LANG):
        return None
    if df["likely_fl_waived"].isna().all():   # trước 2025: 2b không xác định được
        return -1
    d = df
    if "NN" in lang:
        d = d[d["ma_nn"] == NN_BY_COMBO[combo]]
        lang_cols = [NN_SOURCE.get(NN_BY_COMBO[combo], "NN_khac")]
    else:
        lang_cols = list(lang)
    m = d[others].notna().all(axis=1) & d[lang_cols].isna().any(axis=1) \
        & (d["likely_fl_waived"] == 1).fillna(False)
    return int(m.sum())


def run_checks(tables: pd.DataFrame, dmap: pd.DataFrame, skipped: list,
               waived: list | None = None) -> pd.DataFrame:
    rows = []
    add = lambda **k: rows.append(k)

    # 1. p_upper giảm ngặt theo score, nằm trong (0, 1)
    bad = 0
    for (y, d), t in tables.groupby(["year", "dist_id"]):
        p = t.sort_values("score")["p_upper"].to_numpy()
        if not (np.all(np.diff(p) < 0) and p.min() > 0 and p.max() < 1):
            bad += 1
    add(year="", dist_id="", check="p_upper_not_strictly_decreasing", value=bad, expected=0, note="")

    # 2. mọi tổ hợp trong dist_map có bảng
    have = set(map(tuple, tables[["year", "dist_id"]].drop_duplicates().to_numpy()))
    miss = dmap[[(y, d) not in have for y, d in zip(dmap.year, dmap.dist_id)]]
    add(year="", dist_id="", check="dist_map_rows_without_table", value=len(miss), expected=0,
        note="; ".join(sorted(set(f"{y} {d}" for y, d in zip(miss.year, miss.dist_id))))[:500])
    miss_main = miss[miss.is_main == 1]
    add(year="", dist_id="", check="main_rows_without_table", value=len(miss_main), expected=0, note="")
    for y, d, why in skipped:
        add(year=y, dist_id=d, check="skipped_N0", value=0, expected="", note=why)

    # 3. N theo năm cho các tổ hợp truyền thống (để đối chiếu số liệu Bộ)
    for combo in ["A00", "A01", "B00", "C00", "D01"]:
        sub = tables[tables.dist_id.str.match(rf"^{combo}\|")]
        for (y, d), t in sub.groupby(["year", "dist_id"]):
            add(year=y, dist_id=d, check="N", value=int(t["N"].iloc[0]), expected="", note="")

    # 4. tra đi tra lại + 5. cutoff ngoài khoảng bảng (dòng chính)
    main = dmap[dmap.is_main == 1]
    max_err, n_out = 0.0, 0
    out_list = []
    for r in main.itertuples(index=False):
        t = tables[(tables.year == r.year) & (tables.dist_id == r.dist_id)]
        if t.empty or pd.isna(r.cutoff):
            continue
        sc, p = t["score"].to_numpy(), t["p_upper"].to_numpy()
        if r.cutoff < sc.min() or r.cutoff > sc.max():
            n_out += 1
            out_list.append(f"{r.year} {r.program_id} {r.cutoff}")
            continue
        pc = np.interp(r.cutoff, sc, p)
        back = np.interp(pc, p[::-1], sc[::-1])
        max_err = max(max_err, abs(back - r.cutoff))
    add(year="", dist_id="", check="roundtrip_max_abs_err", value=round(max_err, 6), expected="<0.01", note="")
    add(year="", dist_id="", check="cutoff_outside_table_range", value=n_out, expected="",
        note="; ".join(out_list)[:500])
    # 6. thí sinh miễn thi ngoại ngữ bị loại (Methodology 2.2), tổ hợp chính
    main_ids = set(zip(dmap.loc[dmap.is_main == 1, "year"], dmap.loc[dmap.is_main == 1, "dist_id"]))
    for y, d, n_w, n in (waived or []):
        if (y, d) in main_ids and n_w < 0:
            add(year=y, dist_id=d, check="fl_waived_excluded", value="", expected="",
                note="không xác định được trước 2025 (lẫn với thí sinh GDTX, xem README 2b)")
        elif (y, d) in main_ids:
            add(year=y, dist_id=d, check="fl_waived_excluded", value=n_w, expected="",
                note=f"{n_w / (n + n_w):.2%} của N + số bị loại")
    return pd.DataFrame(rows)


def moet_combo_check(trad: pd.DataFrame) -> pd.DataFrame:
    """So N và điểm trung bình 5 tổ hợp truyền thống với số Bộ công bố (qua báo chí)."""
    m = pd.read_csv(MOET_COMBO)
    rows = []
    for r in m.itertuples(index=False):
        for keep in (False, True):
            o = trad[(trad.year == r.year) & (trad.combo == r.combo) & (trad.keep_ct2006 == keep)]
            if o.empty:
                continue
            o = o.iloc[0]
            tag = "incl_ct2006" if keep else "excl_ct2006"
            if keep and r.year != 2025:
                continue                      # chỉ 2025 có ct2006
            if pd.notna(r.n_moet):
                rows.append({"year": r.year, "dist_id": f"{r.combo}|{TRAD[r.combo]}",
                             "check": f"moet_combo_n_{tag}", "value": int(o.n_ours),
                             "expected": f"{r.n_kind} {int(r.n_moet)}",
                             "note": f"chênh {int(o.n_ours) - int(r.n_moet):+d}"})
            rows.append({"year": r.year, "dist_id": f"{r.combo}|{TRAD[r.combo]}",
                         "check": f"moet_combo_mean_{tag}", "value": o.mean_ours,
                         "expected": r.mean_moet,
                         "note": f"chênh {o.mean_ours - r.mean_moet:+.2f}"})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--keep-ct2006", action="store_true",
                    help="giữ thí sinh ct2006 năm 2025 (phân tích độ nhạy)")
    args = ap.parse_args(argv)

    c = pd.read_csv(CUTOFFS, dtype={"program_code": str})
    c = add_is_main_row(c)
    dmap = build_dist_map(c)
    dists = dmap[["year", "combo", "expr", "dist_id"]].drop_duplicates()
    print(f"{len(c)} dòng cutoff -> {len(dists)} phân phối (year, combo, công thức)")

    tables, skipped, waived, trad = [], [], [], []
    for year in YEARS:
        df = pd.read_parquet(RAW_DIR / f"scores_{year}.parquet")
        for combo, expr in TRAD.items():       # đối chiếu số liệu Bộ (Methodology 2.4)
            for keep in (False, True):
                d0 = df if keep else df[df["round"] != "ct2006"]
                s0 = score(d0, combo, expr)
                trad.append({"year": year, "combo": combo, "keep_ct2006": keep,
                             "n_ours": len(s0), "mean_ours": round(s0.mean(), 2)})
        if not args.keep_ct2006:
            df = df[df["round"] != "ct2006"]
        for r in dists[dists.year == year].itertuples(index=False):
            s = score(df, r.combo, r.expr)
            if s.empty:
                skipped.append((year, r.dist_id, "N = 0"))
                print(f"  [cảnh báo] {year} {r.dist_id}: N = 0, bỏ qua")
                continue
            n_w = count_fl_waived(df, r.combo, r.expr)
            if n_w is not None:
                waived.append((year, r.dist_id, n_w, len(s)))
            t = table_from_scores(s)
            t.insert(0, "dist_id", r.dist_id)
            t.insert(0, "year", year)
            tables.append(t)
        print(f"{year}: xong")

    tables = pd.concat(tables, ignore_index=True)
    tables["year"] = tables["year"].astype("int16")

    suffix = "_keep_ct2006" if args.keep_ct2006 else ""
    out_t = OUT_TABLES.with_name(OUT_TABLES.stem + suffix + ".parquet")
    out_c = OUT_CHECK.with_name(OUT_CHECK.stem + suffix + ".csv")
    tables.to_parquet(out_t, index=False)
    if not args.keep_ct2006:
        dmap[["year", "program_id", "combo", "dist_id", "is_main"]].to_csv(OUT_MAP, index=False)
    chk = run_checks(tables, dmap, skipped, waived)
    if MOET_COMBO.exists():
        chk = pd.concat([chk, moet_combo_check(pd.DataFrame(trad))], ignore_index=True)
    chk.to_csv(out_c, index=False, encoding="utf-8-sig")
    print(f"Đã ghi {out_t.name} ({len(tables)} dòng), {OUT_MAP.name}, {out_c.name}")
    print(chk[~chk.check.isin(["N", "fl_waived_excluded"])].to_string(index=False))


if __name__ == "__main__":
    main()
