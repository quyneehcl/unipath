"""Task 7c: bảng so sánh RQ3, hệ số mô hình và hình hệ số.
Chạy từ thư mục gốc repo: python src/rq3_7c.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"

# 1. Bảng so sánh RQ3 (main, toàn bộ 2024–2026)
r = pd.read_csv(REPORTS / "results.csv", encoding="utf-8-sig", dtype={"year": str})
rq3 = r[(r.test_set == "RQ3") & (r.analysis == "main") & (r.subset == "all")
        & (r.year == "all") & (r.field == "all")]
rq3.to_csv(REPORTS / "rq3_summary.csv", index=False, encoding="utf-8-sig")
print(f"rq3_summary.csv: {len(rq3)} dòng")

# 2. Hệ số mô hình
c = pd.read_csv(REPORTS / "ml_coefs.csv", encoding="utf-8-sig")
meta = ["method", "test_year", "n_train", "alpha", "cv_mae", "intercept"]
feats = [x for x in c.columns if x not in meta]
c.to_csv(REPORTS / "rq3_coefs_by_year.csv", index=False, encoding="utf-8-sig")

imp = (c.groupby("method")[feats].apply(lambda d: d.abs().mean())
         .T.dropna(how="all")
         .sort_values("Hybrid", ascending=False))
imp.to_csv(REPORTS / "rq3_coef_importance.csv", encoding="utf-8-sig")
print(imp.round(3).to_string())

# 3. Hình hệ số
fig, ax = plt.subplots(figsize=(7, 5))
imp.plot.barh(ax=ax)
ax.set_xlabel("Mean absolute standardised coefficient, 2024–2026")
ax.set_ylabel("Feature")
ax.set_title("Mean absolute standardised Ridge coefficients (2024–2026)")
ax.legend(title="Method")
fig.tight_layout()
fig.savefig(FIGURES / "rq3_coef_importance.png", dpi=200)
print("Wrote reports/figures/rq3_coef_importance.png")
