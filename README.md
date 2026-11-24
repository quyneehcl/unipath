# UniPath Vietnam

Forecasting Vietnamese university admission cutoffs (điểm chuẩn) from national
THPT exam scores using **percentile mapping**. DATA2010, Group 6, VinUni.

_Progress log, last updated 23 Nov 2026 (2a and 2b re-run after the group decisions of 23 Nov)._

| Step | Status | Script | Output |
|---|---|---|---|
| 1. Clean cutoffs | Done | `src/clean_cutoffs.py` | `data/processed/cutoffs_clean.csv` |
| 2. Clean exam scores (task sheet 2b) | Done | `src/clean_scores.py` | `data/raw/scores_<year>.parquet` (local only), `reports/check_scores.csv` |
| 3. Percentile tables | Not started | `src/build_percentiles.py` | — |
| 4. Percentile mapping | Done | `src/pm.py` | `data/processed/forecasts_pm.csv` |

---

## How to run

```bash
pip install -r requirements.txt
python src/clean_cutoffs.py            # ~1 s
python src/clean_scores.py             # ~2–3 min, needs the raw score files (see below)
```

Raw score files are not in git. Download them from the `sdgedfegw/du-lieu-diem-thi`
repo into `data/diemthi21-26raw/`. The script expects these exact file names:

```
du_lieu_diem_thi_2021.txt          du_lieu_diem_thi_2024.txt
du_lieu_diem_thi_2021_dot_2.txt    du-lieu-diem-thi-2025-ct2018.txt
du_lieu_diem_thi_2022.txt          du-lieu-diem-thi-2025-ct2006.txt
du_lieu_diem_thi_2023.txt          du_lieu_diem_thi_2026 (2).txt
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
   - `formula_change`: the main combo, its formula or the scale changed (4 program-years);
   - `formula_change_any`: anything changed, including combos added/dropped (38 program-years).
   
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

### Known issues
- None open. Fixed 23/11: X79 = Văn + Anh + Tin (`X79: V+A+Ti`, filled in the
  sheet); all 247 source URLs recovered from the `.xlsx`; BK HN 2025–26 merged to
  one row per program-year.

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

## Next: percentile tables (step 3, not started)

Planned for `src/build_percentiles.py` (follows Methodology steps 3–4):
- Score every candidate on every combo needed by the cutoff table, using each
  program-year's own `formula` (weights and scale as published, no linear
  rescaling). English combos use the N1-only `A` column.
- `NN` in a fixed-language combo is mapped by combo code and filtered on `ma_nn`
  (D02 → N2 Nga, D03 → N3 Pháp, D04 → N4, D06 → N6). Do not use `NN_khac`
  directly: it pools N2, N3, N5, N7.
- `KHXH` / `KHTN` columns are used for D78, D81, D83, D90 and D96 (UFM)
  (2021–24 only). These tests no longer exist from 2025, so any combo whose
  distribution ends up with N = 0 is skipped with a warning (no crash).
- Drop `round == "ct2006"` from the 2025 distributions (main results).
- Candidates missing any subject of a combo are left out of that combo (no
  imputation; no English = 10 for waived candidates, Methodology 2.2).
- Output `data/processed/percentile_tables.parquet` with `year, dist_id, score,
  n_ge, n_eq, p_upper, N`, where `n_ge` = candidates with score ≥ s,
  `n_eq` = candidates with score = s, and the **upper-tail mid-rank percentile**
  `p_upper = P(X > s) + ½·P(X = s) = (n_ge − n_eq/2) / N` (Methodology 4.2).
- PM lookup (step 4), **linear interpolation in both directions** on the
  (score, p_upper) points (Methodology 4.2–4.3, updated 23/11):
  - score → percentile: at a score level that has candidates, p = p_upper
    (mid-rank). A cutoff C between two levels a < C < b gets p interpolated
    linearly between p_upper(a) and p_upper(b), *not* P(X > C) (that step
    function does not invert back to C);
  - percentile → score: the score in this year's distribution with the same
    p, interpolated between neighbouring levels, rounded to 2 decimals;
  - `p = np.interp(C, score, p_upper)` and
    `C_hat = np.interp(p, p_upper[::-1], score[::-1])` (scores sorted
    ascending; np.interp needs an increasing x-axis and p_upper decreases).
- Exam scores only, no priority or bonus points (Methodology 3.4).

### Open items
- To decide before step 4: (a) one row per (year, program_id): proposed = keep
  the row with empty `combo_offset` (SPKT 2021: keep the A00 row); (b) cutoff or
  percentile outside the table range: proposed = clip to min/max score and count
  the cases; (c) how to store the `(year, program_id, combo) → dist_id` map.
- UFM 2025–2026 fixed in the sheet (23/11, Thảo Linh): Toán + any 2 of 7 subjects
  (V, L, H, Su, D, KTPL, A), plain 3-subject sum, scale 30 → combo `A00; A01; D01`,
  D96 dropped (no KHXH test from 2025). Base combo stays A00, so
  `formula_change = 0`. 2a re-run; `cutoffs_clean.csv` updated.
- Optional: add more Ministry figures to `data/reference/moet_stats.csv`. Some
  years only have counts or means for a few subjects, and the script picks up any
  new rows automatically.
- Verify regulations if needed for RQ2: foreign-language exemption thresholds per
  year and the 2025 bonus-point cap.

---

## Step 4: Percentile mapping (`src/pm.py`)

```bash
python src/pm.py      # needs step 3: dist_map.csv + percentile_tables.parquet
```

**Inputs from step 3:** `data/processed/percentile_tables.parquet` (`year, dist_id, score,
n_ge, n_eq, p_upper, N`) and `data/processed/dist_map.csv` (`year, program_id, combo,
dist_id, is_main`). pm.py looks each (year, program_id, combo) up in `dist_map` and never
builds `dist_id` itself. The main row comes only from `dist_map.is_main` (decision 23/11);
pm.py checks there is exactly one `is_main = 1` per (year, program_id).

**Lookup rule.** Both directions interpolate linearly between score levels
(`np.interp` on `p_upper`): at a score level candidates actually have, score → p is the
mid-rank `P(X > s) + ½·P(X = s)`; between levels it is interpolated, so score → p → score
returns the same score. Forecast rounded to 2 decimals. Values outside the table are
clamped and flagged `clamped = 1`. `score_to_p(table, C)` and `p_to_score(table, p)` are
module-level functions in pm.py for models.py / evaluate.py to import.

**Which rows.** Every row of `cutoffs_clean.csv` for 2022–2026, none dropped. 2022 rows are
Hybrid training data only (Methodology 5.5). Last year's cutoff for combo c: the row whose `combo_main`
is c, else a shared row listing c, else last year's main row (`status = ok_combo_switch`).

**Status values:** `ok`, `ok_combo_switch`, `ok_derived_combo`, `no_prev_row`,
`missing_in_dist_map`, `missing_dist`. The 6 composite-score rows of 2026 (HCMUS, SPKT) are forecast and kept in the
main results (decision 17/11); step 6 drops them only in the robustness check (Methodology
6.6b: `year == 2026` and those two universities). Non-main per-combo rows are forecast too, with
`is_main = 0`. HCMUS 2025 A01/B08/D07 (9 rows) get `ok_derived_combo`: the school derived them
from A00 with the Ministry's percentile table, so PM on them is circular (decision 24/11).
Drop them from any analysis of non-main rows; they hold the only clamped forecast and 3 of the
6 `p_actual_clamped` rows.

**Output** `data/processed/forecasts_pm.csv`. Shared columns (same names in every
`forecasts_*` file so step 6 can `pd.concat` them): `method` (= "PM"), `pred` (program's
scale), `pred_30`, `actual_30`, `err_30 = pred_30 − actual_30`, and
`p_err = p_t(pred) − p_t(actual)` (MAE in percentile, Methodology 6.3), both looked up in
year t's distribution. Note the sign: a higher score has a smaller upper-tail p, so `p_err`
usually has the opposite sign of `err_30`. PM-specific columns: `p_prev`, the matched previous
row (`prev_combo`, `prev_cutoff`, `prev_scale`, `prev_dist_id`), `dist_id`, `clamped`,
`flag_cert`, `formula_change`. Evaluation only (computed after the forecast): `cutoff`,
`p_actual` = p_t(C_t), `p_shift = p_actual − p_prev` (percentile stability, Methodology 7.1;
for PM, `p_err ≈ −p_shift`, equal up to the 2-dp rounding of `pred`), and
`p_actual_clamped = 1` when the actual cutoff lies outside this year's table, so its percentile
is only the table's edge (6 rows; 2 of them main rows: HCMUE Ngữ văn C00 2026 and HNUE Ngữ văn
C00 2026, cutoff above the top exam score, most likely because it includes priority points).

**For the next steps (5a baselines, 5b models, 6 evaluate, 7b RQ2):**
- **Common test set:** rows with `is_main == 1` and `status` starting with `ok` (36 per year).
  Test years (Methodology 5.5, 7.1, 7.3): **2023–2026** for PM vs baselines (RQ1, n = 144),
  **2024–2026** when ML is compared (RQ3, n = 108). 2022 rows are Hybrid training data only.
  Baselines and ML must be scored on exactly these rows; the robustness check then drops the
  6 composite rows of 2026.
- **Sign:** `err_30 = pred_30 − actual_30`. The Hybrid target in Methodology 5.4,
  e = C − Ĉ_PM, is therefore `-err_30` (= `actual_30 − pred_30` of the PM rows).
- **Features (Methodology 5.3):** C_{t−1}^(30) = `prev_cutoff × 30 / prev_scale`;
  p_{t−1}(C_{t−1}) = `p_prev`; field = `field`; Hybrid also uses PM's `pred_30`.
  Drop `formula_change == 1` rows from training only (keep them in the test set, report separately).
- **ΔMedian / ΔTop10:** not built yet. Read them from the percentile tables with
  `pm.p_to_score(table, 0.5)` (median) and `pm.p_to_score(table, 0.1)` (top-10% threshold),
  table = rows of `percentile_tables.parquet` for one (year, dist_id); this year's `dist_id` and
  last year's `prev_dist_id` are in `forecasts_pm.csv`. Rescale both years to 30 points first.
- **p_err for other methods:** look the method's `pred` and the actual `cutoff` up in the row's
  `dist_id` table with `pm.score_to_p` and take the difference (pred minus actual).
- **Percentile metrics (6.3, 7.1):** drop the 2 main rows with `p_actual_clamped == 1` (both 2026:
  cutoff above the top C00 score, so its percentile is only the table edge) from MAE_pct, for every
  method: n = 142 (PM 0.0357; 0.0353 with them, as a footnote). MAE and within ±0.5 keep all 144.
- **ct2006 sensitivity:** `forecasts_pm_keep_ct2006.csv` = same run on
  `percentile_tables_keep_ct2006.parquet`. MAE (30-pt, main rows):

  | | 2025 | 2026 |
  |---|---|---|
  | Drop ct2006 (main) | 0.984 | 0.891 |
  | Keep ct2006 | 0.986 | 0.889 |
  | Drop ct2006, without 6 composite rows | 0.984 | 1.021 |
  | Keep ct2006, without 6 composite rows | 0.986 | 1.016 |

  Compare like with like: 1.021/1.016 exclude the composite rows; the main table's 2026 is 0.891.
- **Bootstrap clusters:** `program_id`. **RQ2 N per combo:** `N` in `percentile_tables.parquet`, joined on `dist_id`.
