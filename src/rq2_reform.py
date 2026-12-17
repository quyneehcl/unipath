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
  rq2_by_combo.csv        – MAE, bias theo năm × tổ hợp × method (mỗi tổ hợp 1 điểm)  (phân tích 3)
  rq2_regression.csv      – đường thẳng MAE ~ |ΔlogN| trên các điểm tổ hợp (+ x_range), theo
                            method × năm (+ năm 2025 bỏ B00); chỉ mô tả, không p-value (phân tích 3)
  figures/rq2_err_vs_dlogN.png – MAE theo |ΔlogN|, mỗi điểm 1 tổ hợp, panel theo năm

Vì sao hồi quy ở mức tổ hợp (sửa 12/12): |ΔlogN| là thuộc tính của tổ hợp, mọi ngành
cùng tổ hợp chung một giá trị. 36 dòng chính chỉ thuộc 4 tổ hợp (A00, B00, C00, D01),
nên chỉ có 4 điểm thông tin. Hồi quy trên 36 dòng cho cùng hệ số dốc nhưng p-value
coi 36 dòng là độc lập nên quá nhỏ. Vì vậy chỉ báo cáo hệ số dốc (mô tả) và bản bỏ B00.

Chạy từ thư mục gốc repo:  python src/rq2_reform.py
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "reports"
FIG = OUT / "figures"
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


def formula_scale(dist_id: str) -> float:
    """Thang điểm của công thức: thay mọi môn bằng 10 (cùng cách kiểm tra ở bước 2a).
    Vd. 'D01|T+V+2*A' -> 40, 'A00|(2*T+L+H)*3/4' -> 30."""
    expr = re.sub(r"[A-Za-z]+", "10", dist_id.split("|", 1)[1])
    if not re.fullmatch(r"[0-9+\-*/(). ]+", expr):
        raise ValueError(f"Công thức lạ: {dist_id}")
    return float(eval(expr))


def build_combo_stats(pt: pd.DataFrame, fc: pd.DataFrame) -> pd.DataFrame:
    st = pt.groupby(["year", "dist_id"])[["score", "n_eq"]].apply(dist_stats).reset_index()
    # Sửa 14/12: trước đây dist_id không có trong forecasts bị mặc định thang 30, sai với
    # các công thức thang 40 (D01|T+V+2*A 2021, D04, D06, D14, D78, D90). Nay suy thang từ công thức.
    st["scale"] = st["dist_id"].map(formula_scale)
    chk = fc[["dist_id", "year", "scale"]].drop_duplicates(["dist_id", "year"]).merge(st, on=["dist_id", "year"])
    assert (chk["scale_x"] == chk["scale_y"]).all(), "Thang suy từ công thức lệch với forecasts"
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


# ---------- 4. Theo tổ hợp: mỗi tổ hợp × năm × method là 1 điểm ----------
def by_combo(rows: pd.DataFrame) -> pd.DataFrame:
    # abs_dlogN, d_mean, d_top10 giống nhau trong cùng tổ hợp × năm (thuộc tính của tổ hợp)
    g = rows.groupby(["year", "combo_group", "method"])
    return g.agg(n=("abs_err", "size"), abs_dlogN=("abs_dlogN", "mean"), d_mean=("d_mean", "mean"),
                 d_top10=("d_top10", "mean"), MAE=("abs_err", "mean"), bias=("err_30", "mean")).reset_index()


# ---------- 5. Đường thẳng MAE ~ |ΔlogN| trên các điểm tổ hợp (chỉ mô tả) ----------
def regressions(bc: pd.DataFrame) -> pd.DataFrame:
    out = []

    def fit(g, **tags):
        # trọng số theo số ngành: cho đúng hệ số dốc của hồi quy trên từng dòng ngành
        slope, intercept = np.polyfit(g["abs_dlogN"], g["MAE"], 1, w=np.sqrt(g["n"]))
        # x_range: độ rộng |ΔlogN| giữa các tổ hợp; nhỏ (< 0.05) thì hệ số dốc rất nhạy, không diễn giải
        out.append({**tags, "n_rows": int(g["n"].sum()), "n_groups": len(g),
                    "x_range": g["abs_dlogN"].max() - g["abs_dlogN"].min(),
                    "slope": slope, "intercept": intercept})

    for (m, y), g in bc.groupby(["method", "year"]):
        fit(g, sample="all", method=m, year=y)
    for m, g in bc[(bc["year"] == 2025) & (bc["combo_group"] != "B00")].groupby("method"):
        fit(g, sample="2025_drop_B00", method=m, year=2025)
    return pd.DataFrame(out)


# ---------- 6. Hình: MAE theo |ΔlogN|, mỗi điểm 1 tổ hợp ----------
def plot_err_vs_dlogN(bc: pd.DataFrame, path: Path) -> None:
    years = sorted(bc["year"].unique())
    fig, axes = plt.subplots(1, len(years), figsize=(4 * len(years), 3.8), sharey=True)
    colors = {"B1": "#7f7f7f", "PM": "#1f77b4"}
    for ax, y in zip(axes, years):
        for m in METHODS:
            d = bc[(bc["year"] == y) & (bc["method"] == m)]
            ax.scatter(d["abs_dlogN"], d["MAE"], s=d["n"] * 12, color=colors[m], alpha=0.75,
                       label=m, edgecolor="white")
            for _, r in d.iterrows():
                ax.annotate(r["combo_group"], (r["abs_dlogN"], r["MAE"]), fontsize=8,
                            xytext=(4, 3), textcoords="offset points", color=colors[m])
        ax.set_title(str(y))
        ax.set_xlabel("|ΔlogN| of the combination")
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("MAE (30-point scale)")
    axes[0].legend(title="Method (point size = programs)", fontsize=8, title_fontsize=8)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    pt = pd.read_parquet(PROC / "percentile_tables.parquet")
    pm = pd.read_csv(PROC / "forecasts_pm.csv")
    bl = pd.read_csv(PROC / "forecasts_baseline.csv")

    st = build_combo_stats(pt, pd.concat([pm, bl]))
    rows = build_rows(st, pm, bl)
    bc = by_combo(rows)
    tables = {
        "rq2_combo_stats.csv": st,
        "rq2_rows.csv": rows,
        "rq2_mae_by_year.csv": mae_by_year(rows),
        "rq2_by_combo.csv": bc,
        "rq2_regression.csv": regressions(bc),
    }
    OUT.mkdir(exist_ok=True)
    for name, t in tables.items():
        t.to_csv(OUT / name, index=False)
        print(f"Đã ghi reports/{name} ({len(t)} dòng)")
    plot_err_vs_dlogN(bc, FIG / "rq2_err_vs_dlogN.png")
    print("Đã ghi reports/figures/rq2_err_vs_dlogN.png")

    print("\nMAE theo năm:")
    print(tables["rq2_mae_by_year.csv"].round(3).to_string(index=False))
    print("\nHệ số dốc MAE ~ |ΔlogN| năm 2025 (mức tổ hợp, chỉ mô tả):")
    r = tables["rq2_regression.csv"]
    print(r[r["year"] == 2025].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
