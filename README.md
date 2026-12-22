# UniPath Vietnam

Forecasting Vietnamese university admission cutoffs (điểm chuẩn) from national
THPT exam scores, and testing whether **percentile mapping** beats simpler
ways of reusing past cutoffs.

**DATA2010 · Group 6 · VinUniversity**

**Live app:** <https://group6-dsprog.streamlit.app/>

> This is a retrospective backtest on 2023–2026 admission years. It does not
> produce a forecast for the next admission year.

## What this project does

UniPath follows 36 programs at 12 universities over 2021–2026. For each
program and year, it reconstructs the score distribution for the relevant
subject combination (tổ hợp), then asks a simple question:

> If last year's cutoff sat at a certain position in last year's score
> distribution — say, the top 8% — what score sits at the same position in
> this year's distribution?

That is percentile mapping (PM). The project compares PM against historical
baselines and two machine-learning variants, and examines when each method
works or breaks down — in particular around the 2025 exam reform, when the
candidate pool for several subject combinations changed sharply.

## Methods compared

| Method | Idea |
|---|---|
| **B1** | Reuse the previous year's cutoff, adjusted to the current score scale |
| **B2** | Average the previous two years' cutoffs, adjusted to the current scale |
| **PM** | Map the previous cutoff's percentile to the current year's distribution |
| **Ridge** | Predict the change in cutoff with a regularized linear model |
| **Hybrid** | Start from the PM forecast and learn a correction to it |

Results use main rows only (`is_main == 1`, 36 programs per year); non-main
rows are cutoffs derived from the main row by an offset, so they are not
independent observations.

## Key findings

MAE is mean absolute error on the 30-point scale; lower is better. Intervals
are 95% paired cluster-bootstrap confidence intervals, resampling by program.

| Question | Test years | Finding |
|---|---|---|
| **RQ1** — Is PM more accurate than the baselines? | 2023–2026, n = 144 | PM has the lowest MAE (0.814 vs 0.833 for B2 and 0.875 for B1), but the differences are small and not statistically significant: PM − B1 = −0.060 [−0.166, 0.046]. PM is not shown to be more accurate — and it is not shown to be worse, either. |
| **RQ2** — How do errors vary by year and subject combination? | 2023–2026 | PM's MAE peaks in 2025 (0.984), the year of the exam reform, and falls in 2026 (0.891), while B1 keeps rising (0.994 → 1.056). The 2025 breakdown is concentrated in combinations whose candidate pool changed most, especially B00. |
| **RQ3** — Does machine learning help? | 2024–2026, n = 108 | Hybrid has the lowest MAE (0.841 vs 0.852 for PM), but Hybrid − PM = −0.011 [−0.073, 0.050], so the ML correction is not shown to improve PM. Ridge had the highest observed MAE (0.965). Its difference from PM was not statistically significant (Ridge − PM = +0.113 [−0.032, 0.245]). The 95% interval for Ridge minus Hybrid excluded zero when clustering by program (+0.124 [0.001, 0.233]) but included zero when clustering by university ([−0.050, 0.263]). |

![MAE by year and method](reports/figures/mae_by_year.png)

Full tables are in [`reports/`](reports/), and the research-question
notebooks are in [`notebooks/`](notebooks/):
[`7a_rq1.ipynb`](notebooks/7a_rq1.ipynb),
[`7b_rq2.ipynb`](notebooks/7b_rq2.ipynb), and
[`7c_rq3.ipynb`](notebooks/7c_rq3.ipynb).

## Final report

[`reports/report.md`](reports/report.md) is the source of the final report and
[`reports/report.pdf`](reports/report.pdf) the exported version. One command rebuilds it, with every
table and figure, from the committed data:

```bash
pip install -r requirements.txt
python reports/generate_report.py
```

## Quick start: the app

Open the deployed app at <https://group6-dsprog.streamlit.app/>, or run it locally as below.

The Streamlit app is a read-only explorer for the backtest results, with four
tabs: **Overview**, **Explore a program**, **Results** and **Method & notes**. It reads only the exported
files in `data/app/`; it does not recompute metrics or touch raw data.

```bash
pip install -r app/requirements.txt
streamlit run app/webapp.py
```

Then open the URL Streamlit prints (normally `http://localhost:8501`).
See [`app/README.md`](app/README.md) for app-specific notes.

## Quick start: the pipeline

Use **Python 3.12** (3.11 or later works; pandas 3 needs it). Package versions are pinned in
`requirements.txt` (pipeline and notebooks) and `app/requirements.txt` (app); both install into
one environment:

```bash
python3 -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r app/requirements.txt

python src/clean_cutoffs.py       # step 1: clean admission cutoffs
python src/clean_scores.py        # step 2: clean exam scores (needs raw files, see below)
python src/build_percentiles.py   # step 3: percentile tables per combination/formula
python src/pm.py                  # step 4: percentile mapping forecasts
python src/build_percentiles.py --keep-ct2006   # step 4b: sensitivity tables (keep 2025 ct2006)
python src/pm.py --tables data/processed/percentile_tables_keep_ct2006.parquet \
  --out data/processed/forecasts_pm_keep_ct2006.csv   # step 4b: sensitivity PM forecasts
python src/baselines.py --check   # step 5a: B1 and B2 baselines
python src/models.py              # step 5b: Ridge and Hybrid Ridge
python src/evaluate.py            # step 6: evaluation tables and figures
python src/rq1.py                 # step 7a: RQ1 tables
python src/rq2_reform.py          # step 7b: RQ2 tables
python src/rq3_7c.py              # step 7c: RQ3 tables and figure
python src/export_app.py          # export the read-only bundle in data/app/
python reports/generate_report.py # rebuild the final report (runs steps 6-7c, then writes the PDF)
```

The two scripts that need raw exam scores are `clean_scores.py` and `build_percentiles.py`. Without
the raw files, skip them: their aggregate outputs are already in `data/processed/`.

### Raw exam scores

Candidate-level scores are not committed to this repository. They are public in
[github.com/sdgedfegw/du-lieu-diem-thi](https://github.com/sdgedfegw/du-lieu-diem-thi)
(stored with Git LFS, so use the download button on each file page, or `git lfs clone`).
Put these eight files, with their names unchanged, in `data/diemthi21-26raw/`:

| Year | File |
|---|---|
| 2021 | `du_lieu_diem_thi_2021.csv`, `du_lieu_diem_thi_2021_dot_2.csv` |
| 2022 | `du_lieu_diem_thi_2022.csv` |
| 2023 | `du_lieu_diem_thi_2023.csv` |
| 2024 | `du_lieu_diem_thi_2024.csv` |
| 2025 | `du-lieu-diem-thi-2025-ct2018.csv`, `du-lieu-diem-thi-2025-ct2006.csv` |
| 2026 | `du_lieu_diem_thi_2026.csv` |

For example, on macOS or Linux:

```bash
mkdir -p data/diemthi21-26raw && cd data/diemthi21-26raw
for f in du_lieu_diem_thi_2021.csv du_lieu_diem_thi_2021_dot_2.csv du_lieu_diem_thi_2022.csv \
         du_lieu_diem_thi_2023.csv du_lieu_diem_thi_2024.csv du-lieu-diem-thi-2025-ct2018.csv \
         du-lieu-diem-thi-2025-ct2006.csv du_lieu_diem_thi_2026.csv; do
  curl -L -O "https://media.githubusercontent.com/media/sdgedfegw/du-lieu-diem-thi/main/$f"
done
```

`src/clean_scores.py` turns them into `data/raw/scores_<year>.parquet` (also not committed;
about 15 seconds). Older local copies named `.txt` are still accepted. Checked on 21/12/2026:
files downloaded from the link above give byte-identical cleaned score tables.

## Repository structure

```text
unipath/
├── app/          Streamlit app (read-only backtest explorer)
│   ├── frontend-spec/    app specifications
│   └── frontend-tasks/   implementation plan and checklist
├── data/
│   ├── README.md   data dictionary: files, sources, columns
│   ├── cutoffs/    raw cutoff inputs from the group sheet
│   ├── processed/  cleaned cutoffs, percentile tables, forecasts
│   ├── reference/  published Ministry statistics used for checks
│   └── app/        exported bundle read by the Streamlit app
├── docs/
│   └── methodology.md    detailed pipeline, methods, and evaluation rules
├── notebooks/    RQ1, RQ2, and RQ3 analysis notebooks (steps 7a–7c)
├── reports/      final report (report.md, report.pdf), result tables (CSV), figures (PNG)
├── src/          pipeline scripts, one per step
└── tests/
    └── app/      frontend tests
```

## Documentation

- [`docs/methodology.md`](docs/methodology.md) — the full step-by-step
  methodology: data cleaning decisions, percentile-table rules, forecast
  definitions, evaluation rules, robustness checks, and known limitations.
- [`data/README.md`](data/README.md) — data dictionary: files, sources and columns.
- [`reports/README.md`](reports/README.md) — index of result tables and figures, and the script that makes each one.
- [`app/README.md`](app/README.md) — running and deploying the Streamlit app.
- [`app/frontend-spec/`](app/frontend-spec/) — frontend specifications.

## Data and reproducibility notes

- Cutoff inputs live in `data/cutoffs/`; re-download both files after every
  edit to the group sheet, because the `.xlsx` carries the real source URLs
  as hyperlinks.
- Candidate identifiers are dropped during cleaning, rows are shuffled with a
  fixed seed, and only aggregate check tables are committed.
- Every pipeline step writes check tables to `reports/` (for example
  `check_scores.csv` and `check_percentiles.csv`) and stops with an error if
  a validation check fails.
- Bootstrap intervals resample by `program_id`. A sensitivity check resampling
  by university instead gives wider intervals; see the methodology notes.

## Limitations

- The sample is small (36 programs), so year- and field-level findings are
  descriptive, and a non-significant difference is not proof that two methods
  are equal.
- Formula changes, certificate policies, the 2025 exam reform, and the 2026
  composite-score rows all affect comparability across years.
- Percentile stability explains where PM wins only after the cutoff is known,
  so it cannot be used to pick a method in advance.
- Two 2026 cutoffs sit above the top score in their distribution (likely
  because of priority points); they stay in the main MAE and are excluded
  only from percentile-error metrics, as documented in the methodology notes.
