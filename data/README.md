# Data

What each file in `data/` is, where it comes from, and what its columns mean. How the files are
built is described in [`docs/methodology.md`](../docs/methodology.md).

| Folder | Content | In Git? | Made by |
|---|---|---|---|
| `cutoffs/` | Admission cutoffs entered by the group | Yes | Downloaded from the group sheet |
| `reference/` | Ministry (MOET) statistics, for checking only | Yes | Entered by hand; source in each row |
| `processed/` | Clean cutoffs, percentile tables, forecasts | Yes | `src/` steps 1 and 3–5b |
| `app/` | Read-only bundle for the Streamlit app | Yes | `src/export_app.py` |
| `diemthi21-26raw/` | Original exam-score files (8 CSV) | **No** | Downloaded, see [Exam scores](#exam-scores-not-in-git) |
| `raw/` | Cleaned scores, one row per candidate | **No** | `src/clean_scores.py` |

**Scope:** 36 programs at 12 universities in 6 fields, 2021–2026.

**Without the raw exam scores**, everything except `clean_scores.py` and `build_percentiles.py` can
be re-run, because their aggregate outputs are committed in `processed/`. In the pipeline list of the
[main README](../README.md#quick-start-the-pipeline), skip those two scripts.

## Sources

- **Cutoffs:** cutoffs for admission by the national high-school exam, collected by the group from
  university announcements and admission news sites. Every row has its `source_url`.
- **Exam scores:** the public repository
  [sdgedfegw/du-lieu-diem-thi](https://github.com/sdgedfegw/du-lieu-diem-thi). It is **not an
  official Ministry release**, so candidate counts and means are checked against published figures
  (`reports/check_scores.csv`, `reports/check_percentiles.csv`).
- **Reference statistics:** Ministry figures, mostly as reported in the press; the link is in each row.

## Licensing and use

- **Exam scores:** the source repository carries an
  [MIT license](https://github.com/sdgedfegw/du-lieu-diem-thi/blob/main/LICENSE), set by its owner. It
  is not a license or an endorsement from the Ministry. We use the scores for coursework only and do
  not redistribute them: only aggregate tables are committed.
- **Cutoffs and Ministry statistics:** figures published by universities, the Ministry and news sites.
  We entered the numbers by hand and link each row to its source; rights to the original pages stay
  with their publishers.
- **This repository** has no license file, so no reuse rights are granted for its code or tables.
  To reuse the source data, go to the original sources and check their terms.

## `cutoffs/`

`cutoffs_raw.xlsx` is the main input: it keeps the real source links as hyperlinks. `cutoffs_raw.csv`
is the same table (247 rows) for viewing changes on GitHub. Download both again after each sheet edit.

| Column | Meaning |
|---|---|
| `year`, `university`, `program_name`, `field` | Admission year, university, program, field |
| `program_code` | Admission code that year (read as text; codes can change between years) |
| `combo` | Subject combinations sharing this cutoff, main one first |
| `cutoff`, `scale` | Published cutoff and its maximum score (30 or 40) |
| `flag_cert` | Language certificates: 0 = not used, 1 = converted to the language-subject score, 2 = bonus points added |
| `formula` | Score formula by subject; blank = plain sum of three subjects |
| `combo_offset` | Difference from the base combination, e.g. `+0.98 so với A00` |
| `source_url`, `note` | Source and remarks |

## `processed/`

| File | Rows | One row is |
|---|---:|---|
| `cutoffs_clean.csv` | 247 | One cutoff (program × year, or × combination when cutoffs differ) |
| `percentile_tables.parquet` | 157,148 | One score level of one score distribution |
| `dist_map.csv` | 691 | The distribution used by one program, year and combination |
| `forecasts_pm.csv` | 207 | One Percentile Mapping (PM) forecast, 2022–2026 |
| `forecasts_baseline.csv` | 377 | One B1 (2022–2026) or B2 (2023–2026) forecast |
| `forecasts_ml.csv` | 266 | One Ridge or Hybrid forecast, 2024–2026 |
| `baseline_missing_prev.csv` | 37 | A 2022 row that B2 cannot forecast, because the 2020 cutoff was not collected (`k = 2` years back) |
| `percentile_tables_keep_ct2006.parquet`, `forecasts_pm_keep_ct2006.csv` | 159,559 / 207 | Sensitivity version that keeps the 2025 old-programme candidates |

**`cutoffs_clean.csv`** adds to the raw columns:

| Column | Meaning |
|---|---|
| `program_id` | Fixed program identifier across years, e.g. `BKHN_EE1` |
| `combo_main`, `combos` | Main combination; all combinations, separated by `\|` |
| `cutoff_30` | Cutoff on the 30-point scale |
| `formula_change` | 1 if the main combination, its formula or the scale changed from the previous year |
| `formula_change_any` | Same, but also counts combinations added or dropped |
| `row_type` | `shared` = one cutoff for all combinations, `per_combo` = one row per combination |
| `cutoff_jump` | Change in cutoff from the previous year (check column) |
| `flag_nn` | 1 if the formula uses `NN` (a foreign language other than English) |

**`percentile_tables.parquet`**: `year`; `dist_id` (`<combo>|<formula>`); `score`; `n_ge` and `n_eq`
(candidates at or above / exactly at the score); `N` (all candidates in the distribution);
`p_upper = (n_ge − n_eq/2) / N`, so 0.05 means the top 5%.

**Forecast files** share these columns:

| Column | Meaning |
|---|---|
| `method`, `year`, `program_id`, `combo` | Key of the forecast |
| `is_main` | 1 = main row (one per program and year). **Main results use only these rows** |
| `pred`, `pred_30` | Forecast on the published scale and on the 30-point scale |
| `actual_30` | Actual cutoff on the 30-point scale |
| `err_30` | `pred_30 − actual_30` |
| `p_err` | Percentile of the forecast minus percentile of the actual cutoff, in that year's distribution |
| `clamped`, `p_actual_clamped` | 1 if the forecast / actual cutoff lies outside the percentile table |

## `reference/`

- `moet_stats.csv` (47 rows): candidates and mean score by subject, 2021–2026.
- `moet_combo_stats.csv` (11 rows): the same by combination: D01 for 2024; A00, A01, B00, C00 and D01 for 2025–2026. 2021–2023 are missing.

## `app/`

Exported copies of the forecasts, cutoffs, percentile tables and result tables that the app reads.
`metadata.json` records the commit, export time and row counts. Do not edit these files by hand.

## Exam scores (not in Git)

Candidate-level scores are never committed. Download links and file names are in the main README under
[Raw exam scores](../README.md#raw-exam-scores). `src/clean_scores.py` removes candidate numbers,
shuffles the rows and writes `raw/scores_<year>.parquet` (28 columns):

| Year | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---:|---:|---:|---:|---:|---:|
| Candidates | 999,790 | 995,435 | 1,017,584 | 1,061,604 | 1,153,072 | 1,208,863 |

There is one column per subject (`T` Maths, `V` Literature, `A` English, `L` Physics, `H` Chemistry,
`S` Biology, `Su` History, `D` Geography, …). A missing score is left empty, never set to 0. The full
column list is in `docs/methodology.md`, "Column reference". The 22,088 old-programme candidates of 2025
(`round == "ct2006"`) stay in the file but are left out of the main score distributions.
