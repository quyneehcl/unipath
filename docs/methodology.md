# UniPath Vietnam — Methodology and pipeline notes

> Detailed step-by-step notes for the data pipeline, methods, evaluation rules,
> and research-question analyses. For a project overview and quick-start
> instructions, see the [root README](../README.md). All commands in this
> document are run from the repository root.

Forecasting Vietnamese university admission cutoffs (điểm chuẩn) from national
THPT exam scores using **percentile mapping**. DATA2010, Group 6, VinUni.

_Progress log for steps 1–7, last updated 17 Dec 2026. The Step 8 Streamlit app is now in `app/`; see the root README and `app/README.md`._

| Step | Status | Script | Output |
|---|---|---|---|
| 1. Clean cutoffs | Done | `src/clean_cutoffs.py` | `data/processed/cutoffs_clean.csv` |
| 2. Clean exam scores (task sheet 2b) | Done | `src/clean_scores.py` | `data/raw/scores_<year>.parquet` (local only), `reports/check_scores.csv` |
| 3. Percentile tables | Done | `src/build_percentiles.py` | `data/processed/percentile_tables.parquet`, `dist_map.csv`, `reports/check_percentiles.csv` |
| 4. Percentile mapping | Done | `src/pm.py` | `data/processed/forecasts_pm.csv` |
| 5a. Baseline methods | Done | `src/baselines.py` | `data/processed/forecasts_baseline.csv` (B1 + B2) |
| 5b. Ridge, Hybrid Ridge | Done | `src/models.py` | `data/processed/forecasts_ml.csv`, `reports/ml_coefs.csv` |
| 6. Evaluation | Done | `src/evaluate.py` | `reports/results.csv`, `reports/figures/*.png` |
| 7a. RQ1 | Done | `src/rq1.py`, `notebooks/7a_rq1.ipynb` | `reports/rq1_*.csv`, `reports/figures/rq1_*.png` |
| 7b. RQ2 | Done | `src/rq2_reform.py`, `notebooks/7b_rq2.ipynb` | `reports/rq2_*.csv`, `reports/figures/rq2_*.png` |
| 7c. RQ3 | Done | `src/rq3_7c.py`, `notebooks/7c_rq3.ipynb` | `reports/rq3_*.csv`, `reports/figures/rq3_*.png` |
| 8. Streamlit app | In repo | `app/webapp.py` | Read-only backtest explorer using `data/app/` |

---

## How to run

```bash
# Python 3.12 (3.11 or later); same install as README
pip install -r requirements.txt -r app/requirements.txt
python src/clean_cutoffs.py            # ~1 s
python src/clean_scores.py             # ~15 s, needs the raw score files (see below)
python src/build_percentiles.py        # ~2–3 min, step 3
python src/pm.py                       # ~5 s, step 4
python src/baselines.py --check        # ~5 s, step 5a (B1 + B2)
python src/models.py                   # ~10 s, step 5b (Ridge, Hybrid)
python src/evaluate.py                 # ~2 s, step 6: writes reports/results.csv and figures (2,000 bootstrap resamples)
python src/evaluate.py --check         # validates an existing reports/results.csv only
python src/rq1.py                      # ~3 s, step 7a tables (2,000 bootstrap resamples)
python src/rq2_reform.py               # ~5 s, step 7b
python src/rq3_7c.py                   # ~2 s, step 7c tables and coefficient figure
jupyter nbconvert --to notebook --execute --inplace notebooks/7a_rq1.ipynb notebooks/7b_rq2.ipynb notebooks/7c_rq3.ipynb
```

Raw score files are not in git. Download them from
[github.com/sdgedfegw/du-lieu-diem-thi](https://github.com/sdgedfegw/du-lieu-diem-thi) (Git LFS)
into `data/diemthi21-26raw/`, keeping the source names; the README has a download command.
The script expects these exact file names (older `.txt` copies are also accepted):

```
du_lieu_diem_thi_2021.csv          du_lieu_diem_thi_2024.csv
du_lieu_diem_thi_2021_dot_2.csv    du-lieu-diem-thi-2025-ct2018.csv
du_lieu_diem_thi_2022.csv          du-lieu-diem-thi-2025-ct2006.csv
du_lieu_diem_thi_2023.csv          du_lieu_diem_thi_2026.csv
```

Both scripts stop with an error message if a check fails (wrong row count,
duplicate candidate number, score outside 0–10, …).

---

## Step 1: Clean cutoffs

**Input:** `data/cutoffs/cutoffs_raw.xlsx` (main input) and `cutoffs_raw.csv`,
both downloaded from the group sheet. The script reads the `.xlsx` when it is
there, because the real source URLs are only kept as hyperlinks in it; the CSV
is a fallback and makes changes easy to see on GitHub. Re-download both after
every sheet edit.

**Output:** `data/processed/cutoffs_clean.csv`, 247 rows covering 36 programs ×
6 years (2021–2026) at 12 universities. Saved as UTF-8 with BOM so Excel shows
Vietnamese correctly.

### What the script does
1. **Reads and tidies the sheet.** Drops empty rows and "Unnamed" columns, strips
   whitespace, normalises Vietnamese text (NFC). From the `.xlsx` it recovers the
   real URL behind each "Link" cell. Asserts all 36 programs have all 6 years.
2. **Assigns a stable `program_id`** from a hand-written map of
   (university, program name). `program_code` can't be used: 6 programs change
   code over the years (HCMUS _CLC→_DKD, SPKT D→V, UFM C→TH, HNUE A/C/D/PT1).
3. **Splits the combo list.** Separators are mixed (`A00; A01` vs `A00;A01`).
   Saved as `combos` = `A00|A01`; `combo_main` = the first one. This is the
   data-entry convention ("Quy ước nhập liệu"): the first combo typed in the
   cell is the base combo used for the main results, so the order in the sheet
   matters. Program-years with one row per combo get `row_type = per_combo`,
   otherwise `shared`.
4. **Parses the score formula** into `{combo: expression}`. A blank formula means
   a plain sum of the 3 subjects (from a built-in combo → subjects table). Every
   formula is checked: with all subjects = 10 it must equal the scale (30, or 40
   for ULIS 2021–24). Output column `formula` spells out every combo in sheet
   syntax (`A00: (2*T+L+H)*3/4; A01: ...`), defaults included.
5. **Converts to a 30-point scale:** `cutoff_30 = cutoff × 30 / scale` (only the
   12 ULIS rows change). The original `cutoff` is kept.
6. **Marks formula changes** year on year:
   - `formula_change`: the main combo, its formula or the scale changed (6 program-years);
   - `formula_change_any`: anything changed, including combos added/dropped (44 program-years).
   
   Formulas are compared by their subject weights, so `T+V+A` and `V + T + A` count as equal.
   `combo_offset` is kept as written ("+0.98 so với A00"); the script only checks the format.
7. **Special rows:**
   - No `composite_2026` / `cross_method` columns (group decisions 17/11 and 23/11).
     The 6 composite-score rows of 2026 (HCMUS, SPKT) are found in code with
     `year == 2026` and the two university names (Methodology 6.6b).
   - `flag_nn`: the formula uses `NN` (HNUE Ngữ văn D02/D03, 2021–23; 3 rows).
     `NN` here is **not** "any language": D02 = Russian (N2), D03 = French (N3).
     Step 3 must filter on `ma_nn` (decision 23/11).

**`flag_cert`** is copied from the sheet as entered (values confirmed by the
group, 17/11). It says how language certificates (IELTS, SAT…) affect the
exam-score cutoff:

| Value | Meaning |
|---|---|
| 0 | Certificates not used |
| 1 | Certificate converted into the English score of the combo (replaces the exam score), no extra points |
| 2 | Bonus points from certificates added to the admission score; a school that both converts and adds bonus points is also 2 |

Main results keep every row; the robustness check drops `flag_cert = 2` only and
errors are also reported by group 0 / 1 / 2 (Methodology 6.6a).

Main columns follow the agreed table in the project overview: `year, program_id,
university, program_name, field, combo_main, combos, cutoff, scale, cutoff_30,
formula, formula_change, flag_cert, combo_offset`; helper columns
(`program_code, row_type, cutoff_jump, formula_change_any, flag_nn, source_url,
note`) come after them.

### Manual checks (Minh Trí, 20/12/2026)

**Cutoff jumps.** `reports/check_cutoffs.csv` lists 14 year-on-year jumps of 2.5 points or more;
7 are explained by `formula_change_any`. The other 7 were checked by hand against the source pages
(official pages where found). The result is in the `status` and `review` columns, kept in
`JUMP_REVIEW` in `src/clean_cutoffs.py`; the script stops if a new unexplained jump has no review.

| Jump | Status | Evidence |
|---|---|---|
| BKHN_EE1 2022 (26.50 → 23.05), 2023 (→ 25.55) | verified | ts.hust.edu.vn (official) for 2022; aggregators for 2021, 2023 |
| OU_7220209 2024 (23.30 → 20.00) | verified | ou.edu.vn (official) for 2024 |
| UMP_7720301 2022 (24.10 → 20.30), 2023 (→ 23.15) | verified | UMP đề án 2023 and thông tin tuyển sinh 2025 (official PDFs); the 2022 drop is school-wide |
| OU_7220209 2022 (25.90 → 23.20) | partly verified | 2021 value not readable (image only) |
| SPKT_7510301 2022 (26.00 → 23.25) | partly verified | no source found for the 2022 value |

None of the confirmed jumps comes from a data-entry error, so no cutoff was changed.

**UET CN1/CN2 2025–2026 (open item from the task sheet).** Checked against the official UET pages
(tuyensinh.uet.vnu.edu.vn):
- 2025: cutoffs CN1 28.19 and CN2 27.00 match. The official threshold notice gives the D01 formula
  as ((Toán × 2 + Văn + Anh) × 3) / 4, which matches the sheet's `D01: (2*T+A+V)*3/4`. The other
  2025 combos (A00, A01, X06, X26, unweighted) are not listed in the official text that was read.
- 2026: cutoffs CN1 25.00 and CN2 26.63 match. The official post lists no combos; tuyensinh247
  (third party) lists A00, A01, X06 with no D01 and no weights, as in the sheet.

### Known issues
- SPKT_7510301 2022 (23.25) has no working source: the sheet links a 2023 article that does not
  list the program. The program code also changes from 7510301D to 7510301V in 2024 in the sheet;
  the 2026 site labels it "(đào tạo bằng tiếng Việt)". Not confirmed to be the same program.
- OU_7220209 2021 (25.9) could not be read from its source (table is an image).
- Fixed 23/11: X79 = Văn + Anh + Tin (`X79: V+A+Ti`, filled in the sheet); all 247 source URLs
  recovered from the `.xlsx`; BK HN 2025–26 merged to one row per program-year.

---

## Step 2: Clean exam scores (task sheet 2b)

**Input:** 8 raw files, one row per candidate, about 6.4 million rows in total.

| Year | Files | Exam format |
|---|---|---|
| 2021 | main + đợt 2 (second sitting, 12 provinces, COVID) | Old (2006 programme): Toán, Văn, Ngoại ngữ + KHTN or KHXH |
| 2022–2024 | main | Old |
| 2025 | ct2018 (main) + ct2006 (old-programme candidates) | **New (2018 programme): Toán, Văn + 2 electives** |
| 2026 | main | New, after the 2025 province mergers (34 provinces, new codes) |

**Outputs:**
- `data/raw/scores_<year>.parquet`: one file per year, about 11–12 MB each.
  **Not committed** (`data/raw/` is git-ignored): it's candidate-level data and can
  be rebuilt from the script.
- `reports/check_scores.csv`: every check result, aggregate counts only.
- `data/reference/moet_stats.csv`: the Ministry's published per-subject figures,
  with source links.

### Task by task
1. **Load (Tải dữ liệu).** Reads all 8 files with the candidate number (SBD) as
   text. Each file is tagged with `year`, `round` (main / dot2 / ct2006) and
   `programme` (2006 / 2018) from a fixed table in the script.
2. **Column names (Chuẩn hóa tên cột).** Subjects use the same symbols as the
   cutoff formulas, so formulas can later be evaluated directly on the columns.
   The foreign-language score is split by language. See the column table below.
   `KHXH` and `KHTN` (combined tests, 2021–2024 only) are computed as the mean, rounded to 2 decimals like the official score, of
   Sử, Địa, GDCD and of Lý, Hóa, Sinh; a candidate missing any part gets NaN
   (decision 17/11). From 2025 both columns are empty.
3. **Error checks (Kiểm tra lỗi).**
   - Asserts (all pass): no duplicate SBD, every SBD has 8 characters, province
     code = first 2 digits of SBD, all scores 0–10.
   - The original totals in the raw files (`TongDiem`, `KhoiA` … `KhoiD07`) match
     our recomputed totals 100%. They are then dropped.
   - Rows with no score at all are dropped: 4,476 in 2023 (candidates absent from
     every session), 154 in 2025 (placeholder total of 0, 148 of them in
     province 48), and 7 more in 2022 and 2024.
   - Zeros are kept: a 0 is a real failing score (điểm liệt), not missing.
   - Language code fixes: a score without a code is set to N1/English (480 rows in
     2021, 1,159 in 2022, flagged `fl_code_imputed`). A code without a score is
     blanked.
   - Two 2026 English scores (1.69, 2.63) are impossible on the 0.25 step and set
     to missing (`score_flag = 1`).
4. **Candidates without English (Thí sinh không có điểm Anh).** Never filled with
   0, so they stay out of every combo that uses English. Counted per year:

   | | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
   |---|---|---|---|---|---|---|
   | Candidates | 999,790 | 995,435 | 1,017,584 | 1,061,604 | 1,153,072 | 1,208,863 |
   | With English score | 87.5% | 87.0% | 86.1% | 85.4% | 31.0% | 27.7% |
   | `likely_fl_waived` | n/a | n/a | n/a | n/a | 8,660 | 11,912 |

   The drop from 2025 is mainly because English became optional, not because of
   certificate waivers. `likely_fl_waived` = Toán + Văn + 1 elective and no foreign
   language. It is an **upper bound**: a candidate who registered for English but
   missed it looks the same. Before 2025, waived candidates can't be separated
   from continuing-education (GDTX) candidates, so the flag is left blank.
5. **Ministry comparison (So với số liệu của Bộ).** Our per-subject counts and
   means are compared with the Ministry's published figures (via press reports):
   - 2022–2026: counts match exactly or within 31 candidates; means within 0.006.
   - 2021: every subject is about 0.36% below the Ministry's count (about 3,500
     candidates). The source file appears to be missing a block of candidates;
     the cause is unknown. Treat it as a known limitation.
   - Our data gives the 2026 Toán mean as 5.65, which settles the press
     disagreement (5.56 vs 5.65).
6. **Privacy (Bảo mật).** SBD, SBD_New and Nam are dropped. Rows are shuffled
   (fixed seed, so the output is reproducible) and given a new `row_id`.
7. **Export (Xuất file).** One Parquet file per year plus the check table.

### Column reference (`scores_<year>.parquet`)

| Column | Meaning |
|---|---|
| `row_id` | Anonymous row number within the year |
| `year`, `round`, `programme` | 2021–2026; main / dot2 / ct2006; 2006 or 2018 programme |
| `Tinh` | Province code. **2021–2025 use the 63 Ministry codes, 2026 uses the 34 post-merger codes** (e.g. 02 = TP.HCM before, 79 = TP.HCM in 2026) |
| `T`, `V` | Toán, Ngữ văn |
| `L`, `H`, `S` | Vật lý, Hóa học, Sinh học |
| `Su`, `D` | Lịch sử, Địa lý |
| `GDCD` | Giáo dục công dân (old format only) |
| `KTPL` | Kinh tế và Pháp luật (2025–26) |
| `Ti` | Tin học (2025–26) |
| `CNCN`, `CNNN` | Công nghệ Công nghiệp, Công nghệ Nông nghiệp (2025–26) |
| `KHXH`, `KHTN` | Combined tests: mean of Su, D, GDCD / of L, H, S (2021–24 only; NaN if a part is missing). Not counted in `n_mon` |
| `A`, `Tr`, `N` | Tiếng Anh (N1), Tiếng Trung (N4), Tiếng Nhật (N6) |
| `NN_khac`, `ma_nn` | Other foreign languages (Nga, Pháp, Đức, Hàn); the language code |
| `n_mon` | Number of subjects with a score |
| `likely_fl_waived` | 1 = probably certificate-waived from the foreign language exam (2025–26 only, upper bound) |
| `fl_code_imputed` | 1 = language code was missing and set to N1 |
| `score_flag` | 1 = an unusual score (see below) |

Missing score = `NaN` in Python / `NA` in R. A subject the format doesn't have
(e.g. `GDCD` in 2026) is missing for everyone.

### Decisions worth knowing
- **2025 old-programme candidates (`round == "ct2006"`, 22,088 rows after cleaning; none in 2026) stay in
  the parquet but are excluded from the main distributions in step 3** (decision
  23/11): they sat a separate old-format paper, and their KHTN/KHXH papers give
  them all three science or social subjects, which would inflate N for A00, B00,
  C00 … in 2025 and distort Δlog N for RQ2.
- **Subject symbols not in the data-entry convention:** `CNCN`, `CNNN` (two
  Công nghệ papers) and `KTPL` exist only in the score files (2025–26); the
  convention lists just `CN`. No cutoff formula uses them yet. If one does, add
  the symbol to the convention first.
- **1,639 candidates (480 in 2021, 1,159 in 2022) had a foreign-language score
  but no language code** and were set to English (`fl_code_imputed = 1`). Mention
  this in the report's data section.
- **Văn scores off the 0.25 step are kept.** 0.3–0.7% of Văn scores per year are
  not multiples of 0.25. Most are twelfths (6.33, 6.58, or truncated like 2.16),
  which fits averaging three markers' scores. That is likely, though no
  regulation confirming it was found. These values sit in a minority of
  provinces and are below average, so dropping them would bias the data. The
  ones that aren't rounded twelfths (300–900 per year) have `score_flag = 1`.
- **Score steps differ by format.** Old format: Toán and English in steps of 0.2,
  other multiple-choice subjects 0.25. New format: most subjects 0.05, English
  0.25. Percentile tables will be coarser for 2021–24.
- **3-subject candidates in 2025–26 are not all waivers.** About half are missing
  Toán or Văn instead (most likely absent from that session).

### Reading the outputs
- **`reports/check_scores.csv`** has one row per check result, with columns `year`,
  `round`, `check`, `subject`, `value`, `expected`, `note`. Filter on `check`, e.g.
  `moet_n_diff` for the Ministry comparison or `dropped_*` for removed rows.
- **Parquet in Python:** `pd.read_parquet("data/raw/scores_2025.parquet")`
- **Parquet in R:**
  ```r
  library(arrow)   # install.packages("arrow") once
  d <- read_parquet("D:/path/to/unipath/data/raw/scores_2025.parquet")
  View(head(d, 1000))
  ```
- **VS Code:** the Data Wrangler extension opens both CSV and Parquet as a table.

---

## Step 3: Percentile tables (`src/build_percentiles.py`)

```bash
python src/build_percentiles.py                 # main version (~2–3 min)
python src/build_percentiles.py --keep-ct2006   # sensitivity version, keeps 2025 old-programme candidates
```

**What it does, in one sentence:** for every (year, combo, formula) that some cutoff row needs,
it scores every candidate with that formula and counts how many candidates got each score.

**Rules**
- Score = the school's own `formula` for that year (weights and scale exactly as published).
- A candidate missing any subject of the combo is left out of that combo (no filling in, no
  priority points).
- 2025: old-programme candidates (`round == "ct2006"`) are left out (decision 23/11).
- `NN` in a fixed-language combo uses the language code: D02 → N2, D03 → N3, D04 → N4, D06 → N6.
- `KHXH` / `KHTN` exist only until 2024; a combo that ends up with nobody (N = 0) is skipped with a warning.

**Outputs**

| File | One row = | Columns |
|---|---|---|
| `data/processed/percentile_tables.parquet` | one score level of one distribution | `year, dist_id, score, n_ge, n_eq, p_upper, N` |
| `data/processed/dist_map.csv` | one combo of one program in one year | `year, program_id, combo, dist_id, is_main` |
| `reports/check_percentiles.csv` | one check | `year, dist_id, check, value, expected, note` |

- `dist_id` = `"<combo>|<formula>"`, e.g. `A00|(2*T+L+H)*3/4`. **Never build it yourself, read it from `dist_map.csv`.**
- `n_ge` = candidates with score ≥ s, `n_eq` = candidates with score = s, `N` = candidates in the distribution.
- `p_upper` = share of candidates **above** this score, counting half of those exactly on it:
  `p_upper = (n_ge − n_eq/2) / N`. Small `p_upper` = high score (e.g. 0.05 = top 5%).
- `is_main = 1` marks the **main row**: one per program per year (the combo listed first on the
  row with no `combo_offset`). Every other combo row has `is_main = 0`.

**Checks (all pass):** `p_upper` strictly decreasing in every table; every `dist_map` row has a
table; score → p → score gives back the same score; N and mean of A00, A01, B00, C00, D01 match
the Ministry's 2024–2026 figures (mean within 0.01). Ministry figures for 2021–2023 are still missing.

---

## Step 4: Percentile mapping (`src/pm.py`)

```bash
python src/pm.py                                                         # main version
python src/pm.py --tables data/processed/percentile_tables_keep_ct2006.parquet \
                 --out data/processed/forecasts_pm_keep_ct2006.csv       # sensitivity version
```

**The idea:** last year's cutoff sat at some position in last year's distribution (say, top 8%).
The forecast is the score at the same position (top 8%) in this year's distribution.

**How, for each cutoff row of year t (2022–2026):**
1. Find last year's cutoff for the same program and combo.
2. Look up its `p_upper` in last year's table → `p_prev`.
3. Find the score with that `p_upper` in this year's table → `pred` (rounded to 2 decimals).

Between two score levels both lookups interpolate linearly, so going score → p → score always
returns the same score. Values outside a table are clipped to its edge and flagged.

If last year has no row for this combo, PM maps from last year's main combo instead
(`status = ok_combo_switch`, 9 non-main rows, e.g. SPKT 2025 C01 from A00).

**Output `data/processed/forecasts_pm.csv`** (207 rows: 180 main + 27 non-main)

| Column | Meaning |
|---|---|
| `method` | always `"PM"` |
| `pred`, `pred_30` | forecast on the program's scale / on the 30-point scale |
| `actual_30` | actual cutoff on the 30-point scale |
| `err_30` | `pred_30 − actual_30` (positive = forecast too high) |
| `p_err` | `p_t(pred) − p_t(actual)`, both looked up in this year's table |
| `is_main` | 1 = main row (counts in results), 0 = non-main row |
| `status` | `ok` or `ok_combo_switch` |
| `p_prev`, `prev_combo`, `prev_cutoff`, `prev_scale`, `prev_dist_id`, `dist_id` | what the forecast was built from |
| `clamped` | 1 if a lookup went outside a table (0 main rows) |
| `p_actual`, `p_shift`, `p_actual_clamped` | evaluation only: actual cutoff's position this year, change from `p_prev`, 1 if the actual cutoff is outside this year's table |
| `flag_cert`, `formula_change`, `combo_offset`, `cutoff`, `scale` | copied from `cutoffs_clean.csv` |

Watch the sign of `p_err`: a higher score has a **smaller** `p_upper`, so `p_err` usually has
the opposite sign of `err_30`. MAE uses absolute values, so this does not matter there.

**Results, main rows, MAE on the 30-point scale**

| Year | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|
| PM | 0.955 | 0.701 | 0.681 | 0.984 | 0.891 |
| PM keeping 2025 ct2006 candidates | 0.955 | 0.701 | 0.681 | 0.986 | 0.889 |

Leaving the ct2006 candidates out changes MAE by less than 0.01, so that choice does not affect conclusions.

---

## Step 5a: Baselines (`src/baselines.py`)

Two historical-cutoff baselines are implemented:

- **B1:** Uses the previous year's cutoff, adjusted to the current
  year's score scale.
- **B2:** Uses the average of the previous two years' cutoffs,
  with both cutoffs adjusted to the current year's score scale.

B1 produces forecasts for 2022–2026.
B2 produces forecasts for 2023–2026 because it requires two
previous years of historical data.

Both methods are written to one file, `data/processed/forecasts_baseline.csv`
(column `method` = `B1` / `B2`; B1 207 rows, B2 170 rows). Columns follow the shared
convention: `err_30` = forecast − actual (30-point scale) and `p_err` = p_t(forecast) − p_t(actual),
both looked up in year t's percentile table with the same interpolation as PM.
`clamped = 1` marks forecasts outside the score range of that table
(B1: HCMUE Ngữ văn 2026 C00, HCMUS 2025 B08; B2: the same two plus HNUE Ngữ văn 2026 C00).
`p_actual` and `p_actual_clamped` are copied from the same lookup and match `forecasts_pm.csv`.
Rows with no t−1 / t−2 cutoff are listed in `data/processed/baseline_missing_prev.csv`.

```bash
python src/baselines.py --check
```

---
## Step 5b: Ridge and Hybrid Ridge (`src/models.py`)

```bash
python src/models.py           # ~10 s, writes forecasts_ml.csv and ml_coefs.csv
python src/models.py --check   # validate an existing forecasts_ml.csv
```

**The idea:** two learned corrections to the forecast, both fitted on past years only, with an
expanding training window. Ridge predicts how much the cutoff will move. Hybrid starts from the PM
forecast and predicts how much PM will miss.

- **Ridge** predicts the change in the 30-point cutoff, `dC_30 = C_t − C_{t−1}`, and forecasts
  `pred_30 = C_{t−1} + dC_30_hat`.
- **Hybrid** predicts the PM error, `e_pm_30 = C_t − pred_30(PM)`, and forecasts
  `pred_30 = pred_30(PM) + e_pm_30_hat`. It learns only a correction to PM.

**Features (10):** `C_prev_30`, `p_prev`, `dMedian`, `dTop10` (change in the median and top-10%
score between the two distributions, on the 30-point scale), and six field dummies. Hybrid adds
`pm_pred_30`.

**Training rule.** For test year t, train on 2022 to t−1, main rows only (`is_main == 1`),
excluding rows with `formula_change == 1`. This drops 4 training rows (ULIS 2025 ×3, UET_CN8 2022).
Training sizes are 71, 107 and 140 rows for test years 2024, 2025 and 2026.

**Fitting.** `Pipeline(StandardScaler, Ridge)` with `GridSearchCV` over `alpha` in
`logspace(−3, 3, 13)`, using leave-one-year-out CV on the training years only. The test set is
never used to choose `alpha`.

**Output**

`data/processed/forecasts_ml.csv`: 266 rows, 133 per method (108 main + 25 non-main). Columns
match `forecasts_pm.csv` and `forecasts_baseline.csv` (`method, year, program_id, combo, is_main,
pred, pred_30, actual_30, err_30, p_err`), so step 6 can stack the three files.

`reports/ml_coefs.csv`: 6 rows, one per method and test year, with `n_train`, `alpha`, `cv_mae`,
`intercept`, and one coefficient per feature (on standardised features).

**Limitations**

- **Alpha sits on the grid edge in 2024 and 2025.** For both methods the CV selects `alpha = 1000`,
  the upper end of the grid. Ridge 2026 selects `alpha = 0.001`, the lower end. Hybrid 2026 selects
  `alpha = 1.0`, inside the grid. Edge choices mean the CV curve did not show a clear optimum.
- **In 2024 and 2025 the models are close to a constant shift.** With `alpha = 1000`, every feature
  coefficient is below 0.05 in absolute value. The forecast is then approximately the baseline
  (`C_prev_30` for Ridge, `pm_pred_30` for Hybrid) plus the training intercept. The Hybrid intercepts
  are negative (−0.31 in 2024, −0.26 in 2025), so the correction is a downward shift of PM.
- **In 2026 the coefficients are large and not individually interpretable.** `C_prev_30` and
  `p_prev` are strongly correlated, so their separate coefficients (e.g. 0.82 and 1.03 for Ridge)
  should not be read as the importance of each feature.
- **Small training samples.** The 2024 test year has two training years (2022–2023), so two
  leave-one-year-out folds with about 36 main rows each. Results for 2024 should be read with caution.
- **Non-main rows are descriptive only.** Their cutoffs are set from the main row, so they are not
  independent observations. Use `is_main == 1` for every statistic.

**Notes**

- `status` is `ok` or `clamped` (`clamped == 1`: forecast outside the year's percentile table).
  PM uses `ok` and `ok_combo_switch`, so do not filter the three files on `status` together.
- OU 2026 (OU_7220204 and OU_7220209, both `D01`) have `formula_change == 1` and are in the test set; report them separately.

---


## Rules for the next steps (5b, 6, 7)

**1. Count main rows only.** Results use `is_main == 1` (36 rows per year).
Non-main rows (`is_main = 0`, 27 rows) are cutoffs the school set from the main row
(main cutoff ± offset), so they add no independent information and would count one program
several times. Report them only as a side table, if at all.

**2. Test years** (Methodology 5.5):

| Comparison | Years | n (main rows) |
|---|---|---|
| PM vs baselines (RQ1) | 2023–2026 | 144 |
| All methods incl. Ridge/Hybrid (RQ3) | 2024–2026 | 108 |

2022 rows are training data for Hybrid only. Every method must be scored on exactly these rows.
Take the list of test rows from `forecasts_pm.csv` and join every method to it
(do not filter by `status`: PM and the baselines use different status names):

```python
pm = pd.read_csv("data/processed/forecasts_pm.csv")
keys = ["year", "program_id", "combo"]
test = pm.loc[(pm.is_main == 1) & pm.year.between(2023, 2026),
              keys + ["p_actual_clamped"]]                      # 144 rows (108 for 2024–2026)
fc = pd.concat([pm, pd.read_csv("data/processed/forecasts_baseline.csv")])
scored = test.merge(fc.drop(columns="p_actual_clamped"), on=keys)
assert (scored.groupby("method").size() == len(test)).all()     # same rows for every method
```

**3. Robustness checks** (Methodology 6.6): drop `flag_cert == 2`; drop the 6 composite-score
rows of 2026 (`year == 2026` and university HCMUS or SPKT).

**4. Same column names** in `forecasts_baseline.csv` and `forecasts_ml.csv`:
`method, year, program_id, combo, is_main, pred, pred_30, actual_30, err_30, p_err`.
Step 6 stacks the three files with `pd.concat`.

**5. Useful snippets**
```python
import pandas as pd
from src.pm import score_to_p, p_to_score      # both interpolate, same rule as PM

fc = pd.read_csv("data/processed/forecasts_pm.csv")
tables = pd.read_parquet("data/processed/percentile_tables.parquet")
main = fc[fc.is_main == 1]

def table(year, dist_id):
    return tables[(tables.year == year) & (tables.dist_id == dist_id)]

# p_err for another method (pred minus actual, in this year's table)
t = table(row.year, row.dist_id)
p_err = score_to_p(t, row.pred) - score_to_p(t, row.cutoff)

# Ridge/Hybrid features (Methodology 5.3)
C_prev_30 = main.prev_cutoff * 30 / main.prev_scale     # C_{t-1} on 30 points
p_prev    = main.p_prev                                 # p_{t-1}(C_{t-1})
median    = p_to_score(t, 0.5)                          # ΔMedian: this year minus last year (prev_dist_id), both × 30/scale
top10     = p_to_score(t, 0.1)                          # ΔTop10: same way
```
- Hybrid target (Methodology 5.4): `actual_30 − pred_30` of the PM rows (= `−err_30`).
- Do not train on `formula_change == 1` rows; keep them in the test set and report them separately.
- Bootstrap: resample by `program_id`. RQ2 combo size: `N` in `percentile_tables.parquet`.

## Step 6: Evaluation (`src/evaluate.py`)

Install the requirements, then run the evaluation. The shorter bootstrap is useful while
developing; the default run uses 2,000 resamples. Both commands write `reports/results.csv`
and the PNGs under `reports/figures/`.

```bash
# Python 3.12 (3.11 or later); same install as README
pip install -r requirements.txt -r app/requirements.txt
python src/evaluate.py --n-boot 200
python src/evaluate.py
python src/evaluate.py --check
```

The evaluation scores main rows only. RQ1 covers 2023–2026 for B1, B2, and PM (144 rows);
RQ3 covers 2024–2026 for all five methods (108 rows). Bootstrap confidence intervals use paired
cluster resampling by `program_id`.

### `reports/results.csv`

Each row is one result for an analysis, test set, subset, period/year/field, method, and metric.
The columns are:

| Column | Meaning |
|---|---|
| `analysis` | `main`, `robustness`, `descriptive`, `sensitivity`, or `by_field` |
| `test_set` | `RQ1` or `RQ3` |
| `subset` | `all` or the subset label listed below |
| `period` | Overall test years or a test-period split |
| `year` | A specific test year, or `all` for an aggregate |
| `field` | A field name for `by_field`; otherwise `all` |
| `method` | Forecast method; for `diff_MAE`, the compared pair as `A - B` |
| `metric` | `MAE`, `within05`, `MAE_p`, `bias`, or `diff_MAE` |
| `value` | Metric estimate; `within05` is a proportion and `diff_MAE` is first method minus second |
| `ci_lo`, `ci_hi` | Bootstrap confidence interval bounds (empty for point-only rows) |
| `significant` | `1` when a `diff_MAE` interval excludes zero, otherwise `0` |
| `n` | Number of scored rows contributing to the estimate |

`MAE` is the mean absolute error on the 30-point scale; `within05` is the proportion with
absolute error at most 0.5; `MAE_p` is mean absolute percentile error excluding clamped actual
percentiles; and `bias` is mean `err_30` (forecast minus actual). A negative `diff_MAE` favors
the first method.

### Subsets and figures

- `robustness`: `drop_flag_cert2` excludes rows with `flag_cert == 2`;
  `drop_composite2026` excludes the six 2026 HCMUS/SPKT composite rows. Both include point
  summaries and bootstrap intervals.
- `descriptive`: `flag_cert0`, `flag_cert1`, `flag_cert2`, and `formula_change1` (all
  `formula_change == 1` rows; ULIS 2025 ×3 and OU 2026 ×2 in these test sets) have summaries
  only, with no bootstrap.
- `sensitivity`: `keep_ct2006` reports PM using `forecasts_pm_keep_ct2006.csv` for comparison
  with the main PM rows (no bootstrap). `cluster_university` (added 17/12) repeats the main
  analysis with the 12 universities as bootstrap clusters instead of the 36 programs; point
  estimates equal the main rows, only the CIs change. Ridge − Hybrid is significant with
  programs as clusters ([0.001, 0.233]) but not with universities ([−0.050, 0.263]).
- `by_field`: descriptive summaries for each field, without bootstrap.

The script saves `mae_by_year.png`, `forest_diff_mae.png`, `err_30_by_method.png`, and
`mae_by_field.png` in `reports/figures/`.

**6. Percentile metrics leave out the 2 clamped rows (decided 1/12).** `MAE_p` is computed
without the 2 main rows with `p_actual_clamped == 1` (HCMUE and HNUE Ngữ văn C00 2026: the
cutoffs are above the top exam score, most likely because of priority points), for every method:
n = 142 for 2023–2026, 106 for 2024–2026. Reason: both the actual cutoff and the forecasts sit at
the top of the table, so `p_err` is about 0 even when the forecast is 2 points off (PM),
which would reward every method for free. MAE and Within ±0.5 keep all rows (144 / 108).
Leaving them out changes MAE_p by under 0.001 and does not change the ranking.
```python
mae_p = scored[scored.p_actual_clamped == 0].groupby("method").p_err.apply(lambda v: v.abs().mean())
```

**7. RQ2 regression uses one point per combo (decided 12/12).** Within each test year, the 36
main rows cover only four combos (A00: 20 programs, D01: 8, B00: 6, C00: 2), and programs within
a combo share the same |Δlog N|. A weighted fit on the four combo-level MAEs reproduces the
row-level slope, with program counts as weights (passed to `np.polyfit` as `w = sqrt(n)`,
because `polyfit` weights the residuals before squaring them). We report descriptive slopes
without p-values and repeat the 2025 fit without B00 to show how much the slope depends on that
combo. We interpret the 2025 slopes only: in 2023, 2024 and 2026 the span of |Δlog N| across
the four combos is below 0.05 (`x_range` in `reports/rq2_regression.csv`), so the slope swings
with small changes in MAE (e.g. −29.3 for B1 in 2024). Without B00 the 2025 span is only 0.19,
so that slope is unstable too.

## Step 7: Answers to the research questions (notebooks)

Run the notebooks from the repo root or from `notebooks/`; each reads only files in
`reports/` and `data/processed/`, and is saved with its outputs. Main rows only.

| | Notebook | Headline (MAE on the 30-point scale, 95% paired cluster bootstrap CI) |
|---|---|---|
| RQ1 | `7a_rq1.ipynb` | 2023–2026, n = 144: PM 0.814, B2 0.833, B1 0.875. PM − B1 = −0.060 [−0.166, 0.046], PM − B2 = −0.019 [−0.133, 0.096]: PM is not shown to be more accurate. Its lead comes mostly from the 5 `formula_change = 1` rows and from programs whose percentile is stable. |
| RQ2 | `7b_rq2.ipynb` | PM MAE peaks in 2025 (0.984) and falls in 2026 (0.891); B1 keeps rising (0.994 → 1.056). Combo-level slope of MAE on \|Δlog N\| in 2025 is descriptive only (4 combos, sign flips without B00). |
| RQ3 | `7c_rq3.ipynb` | 2024–2026, n = 108: Hybrid 0.841, PM 0.852, B2 0.898, B1 0.925, Ridge 0.965. Hybrid − PM = −0.011 [−0.073, 0.050] (not shown); Ridge − Hybrid = +0.124: [0.001, 0.233] with programs as clusters, [−0.050, 0.263] with universities, so Hybrid's advantage over Ridge is sensitive to the clustering level. |

`src/rq1.py` writes the RQ1 tables the 7a notebook reads (the notebook draws the figures):
`reports/rq1_summary.csv` (RQ1 main rows of `results.csv`), `rq1_ci.csv` (bootstrap CIs for
MAE, n = 144, and MAE_p, n = 142; the MAE part reproduces `results.csv`), `rq1_head_to_head.csv`,
`rq1_by_field.csv`, `rq1_forest_field.csv` (PM − B1 / PM − B2 by field, bootstrap over the field's
6 programs, descriptive), `rq1_robustness.csv` (including the added `drop_formula_change` bootstrap),
`rq1_stability_rows.csv`, `rq1_stability.csv` and `rq1_stability_rho.csv`. Every `rq1_*.csv` has an
`n` column and a `source` column naming its input file(s), as the RQ1 task plan requires. MAE_p
differences are not significant either: PM − B1 = −0.003 [−0.011, 0.004], PM − B2 = +0.002
[−0.006, 0.009].
`src/rq3_7c.py` writes `reports/rq3_summary.csv`, `rq3_coefs_by_year.csv`,
`rq3_coef_importance.csv` and the figures `rq3_coef_importance.png` and `rq3_forest.png` in
`reports/figures/` (the 7c notebook displays the forest plot); the 7c notebook checks
its coefficient table against `rq3_coef_importance.csv` and writes `rq3_summary_table.csv` and
`reports/figures/rq3_mae_by_year_all_methods.png`. In `results.csv`, the formula-change and
robustness blocks appear for more than one `period` and with both point and bootstrap rows, so
always filter on `period` and, for point estimates, `ci_lo.isna()`.
