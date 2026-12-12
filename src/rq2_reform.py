"""
Bước 7b – RQ2: Cải cách năm 2025 ảnh hưởng thế nào đến dự báo? (Methodology mục 7.2)

Đầu vào:
  data/processed/percentile_tables.parquet  (year, dist_id, score, n_ge, n_eq, p_upper, N)
  data/processed/forecasts_pm.csv
  data/processed/forecasts_baseline.csv
Đầu ra (reports/):
  rq2_combo_stats.csv     – N, điểm TB, top 10% (thang 30) của mỗi dist_id × năm      (phân tích 1)
  rq2_rows.csv            – từng dòng dự báo B1/PM kèm thước đo thay đổi tổ hợp      (để vẽ scatter)
  rq2_mae_by_year.csv     – MAE, within05, bias theo năm × method + PM−B1 kèm CI     (phân tích 2)
  rq2_by_combo_2025.csv   – MAE, bias theo nhóm tổ hợp × method, năm 2025             (phân tích 3)
  rq2_regression.csv      – hồi quy abs_err ~ abs_dlogN theo method × năm (+ bỏ B00)  (phân tích 3)

Chạy từ thư mục gốc repo:  python src/rq2_reform.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "reports"
METHODS = ["B1", "PM"]
TEST_YEARS = range(2023, 2027)
N_BOOT = 5000
SEED = 2010


# ---------- 1. Thống kê phân phối mỗi dist_id × năm ----------
def dist_stats(g: pd.DataFrame) -> pd.Series:
    w, s = g["n_eq"].to_numpy(), g["score"].to_numpy()
    n = w.sum()
    srt = g.sort_values("score", ascending=False)
    top10 = srt.loc[srt["n_eq"].cumsum() >= 0.1 * n, "score"].iloc[0]
    return pd.Series({"N": n, "mean": (w * s).sum() / n, "top10": top10})


def build_combo_stats(pt: pd.DataFrame, fc: pd.DataFrame) -> pd.DataFrame:
    st = pt.groupby(["year", "dist_id"]).apply(dist_stats).reset_index()
    scale = fc[["dist_id", "year", "scale"]].drop_duplicates(["dist_id", "year"])
    st = st.merge(scale, on=["dist_id", "year"], how="left")
    st["scale"] = st["scale"].fillna(30)          # dist_id không xuất hiện trong forecasts: mặc định thang 30
    st["mean_30"] = st["mean"] * 30 / st["scale"]
    st["top10_30"] = st["top10"] * 30 / st["scale"]
    st["combo"] = st["dist_id"].str.split("|").str[0]
    return st[["year", "dist_id", "combo", "scale", "N", "mean_30", "top10_30"]]


# ---------- 2. Gắn thay đổi tổ hợp vào từng dự báo ----------
def build_rows(st: pd.DataFrame, pm: pd.DataFrame, bl: pd.DataFrame) -> pd.DataFrame:
    # cặp phân phối mà PM ánh xạ: dist_id (năm t) và prev_dist_id (năm t-1)
    key = pm[["year", "program_id", "combo", "dist_id", "prev_dist_id"]]
    cur = st.rename(columns={"N": "N_t", "mean_30": "mean_t", "top10_30": "top10_t"})
    prv = st.assign(year=st["year"] + 1).rename(columns={
        "dist_id": "prev_dist_id", "N": "N_prev", "mean_30": "mean_prev", "top10_30": "top10_prev"})
    ch = (key.merge(cur[["year", "dist_id", "N_t", "mean_t", "top10_t"]], on=["year", "dist_id"], how="left")
             .merge(prv[["year", "prev_dist_id", "N_prev", "mean_prev", "top10_prev"]],
                    on=["year", "prev_dist_id"], how="left"))
    ch["dlogN"] = np.log(ch["N_t"] / ch["N_prev"])
    ch["abs_dlogN"] = ch["dlogN"].abs()
    ch["d_mean"] = ch["mean_t"] - ch["mean_prev"]
    ch["d_top10"] = ch["top10_t"] - ch["top10_prev"]

    cols = ["method", "year", "program_id", "university", "program_name", "field", "combo", "is_main", "err_30"]
    fc = pd.concat([pm[cols], bl[cols]])
    fc = fc[(fc["is_main"] == 1) & fc["year"].isin(TEST_YEARS) & fc["method"].isin(METHODS)]
    rows = fc.merge(ch.drop(columns="dist_id").merge(key[["year", "program_id", "combo", "dist_id"]]),
                    on=["year", "program_id", "combo"], how="left")
    rows["combo_group"] = rows["dist_id"].str.split("|").str[0]
    rows["abs_err"] = rows["err_30"].abs()
    assert rows["dlogN"].notna().all(), "Có dòng thiếu thước đo thay đổi tổ hợp"
    return rows


# ---------- 3. MAE theo năm + chênh lệch PM − B1 ----------
def paired_boot(d: np.ndarray, rng) -> tuple[float, float]:
    bs = rng.choice(d, (N_BOOT, len(d))).mean(axis=1)
    return tuple(np.percentile(bs, [2.5, 97.5]))


def mae_by_year(rows: pd.DataFrame) -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    out = []
    for (y, m), g in rows.groupby(["year", "method"]):
        out.append({"year": y, "method": m, "n": len(g), "MAE": g["abs_err"].mean(),
                    "within05": (g["abs_err"] <= 0.5).mean(), "bias": g["err_30"].mean()})
    w = rows.pivot_table(index=["year", "program_id"], columns="method", values="abs_err")
    for y, g in w.groupby(level="year"):
        d = (g["PM"] - g["B1"]).to_numpy()   # mỗi ngành 1 dòng chính/năm -> ghép cặp theo program_id
        lo, hi = paired_boot(d, rng)
        out.append({"year": y, "method": "PM-B1", "n": len(d), "MAE": d.mean(),
                    "ci_lo": lo, "ci_hi": hi, "significant": int(hi < 0 or lo > 0)})
    return pd.DataFrame(out)


# ---------- 4. Theo nhóm tổ hợp năm 2025 ----------
def by_combo_2025(rows: pd.DataFrame) -> pd.DataFrame:
    g = rows[rows["year"] == 2025].groupby(["combo_group", "method"])
    return g.agg(n=("abs_err", "size"), abs_dlogN=("abs_dlogN", "mean"), d_mean=("d_mean", "mean"),
                 d_top10=("d_top10", "mean"), MAE=("abs_err", "mean"), bias=("err_30", "mean")).reset_index()


# ---------- 5. Hồi quy abs_err ~ abs_dlogN ----------
def regressions(rows: pd.DataFrame) -> pd.DataFrame:
    out = []

    def fit(g, **tags):
        r = stats.linregress(g["abs_dlogN"], g["abs_err"])
        out.append({**tags, "n": len(g), "n_groups": g["abs_dlogN"].round(4).nunique(),
                    "slope": r.slope, "se": r.stderr, "p": r.pvalue, "intercept": r.intercept, "r": r.rvalue})

    for (m, y), g in rows.groupby(["method", "year"]):
        fit(g, sample="all", method=m, year=y)
    for m, g in rows[(rows["year"] == 2025) & (rows["combo_group"] != "B00")].groupby("method"):
        fit(g, sample="2025_drop_B00", method=m, year=2025)
    return pd.DataFrame(out)


def main():
    pt = pd.read_parquet(PROC / "percentile_tables.parquet")
    pm = pd.read_csv(PROC / "forecasts_pm.csv")
    bl = pd.read_csv(PROC / "forecasts_baseline.csv")

    st = build_combo_stats(pt, pd.concat([pm, bl]))
    rows = build_rows(st, pm, bl)
    tables = {
        "rq2_combo_stats.csv": st,
        "rq2_rows.csv": rows,
        "rq2_mae_by_year.csv": mae_by_year(rows),
        "rq2_by_combo_2025.csv": by_combo_2025(rows),
        "rq2_regression.csv": regressions(rows),
    }
    OUT.mkdir(exist_ok=True)
    for name, t in tables.items():
        t.to_csv(OUT / name, index=False)
        print(f"Đã ghi reports/{name} ({len(t)} dòng)")

    print("\nMAE theo năm:")
    print(tables["rq2_mae_by_year.csv"].round(3).to_string(index=False))
    print("\nHồi quy năm 2025:")
    r = tables["rq2_regression.csv"]
    print(r[r["year"] == 2025].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
