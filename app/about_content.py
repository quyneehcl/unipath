"""Static About, notebook conclusions, and glossary copy for Tab 2."""

PROJECT_OVERVIEW = """\
UniPath Vietnam evaluates methods for forecasting university-program cutoffs from
previous admission years. This read-only backtest covers the programs in the exported data
for test years 2023–2026. It is retrospective evidence, not a forecast for the next admission
year.

### Research questions

- **RQ1:** Is Percentile Mapping (PM) more accurate than raw-score baselines, and does its
  accuracy depend on how stable cutoffs are in percentile terms?
- **RQ2:** How do forecast errors vary by test year and subject combination, and how do
  they relate descriptively to changes in the candidate pool?
- **RQ3:** Does machine learning improve cutoff forecasts, and which approach works best?

### Forecast methods

- **B1:** Reuse the previous year's cutoff.
- **B2:** Average the previous two years' cutoffs.
- **PM:** Map the previous cutoff's percentile to the current year's score distribution.
- **Ridge:** Predict the change from last year's cutoff (on the 30-point scale) with a
  regularized linear model.
- **Hybrid:** Apply a learned correction to the PM forecast.

### Scope and limitations

Results use the exported 2023–2026 backtest on the available programs and years. Small
samples limit power; year- and field-level findings are descriptive, and a non-significant
difference is not proof that methods are equal. Formula changes, certificate policies, the
2025 exam reform, and the 2026 composite-score rows affect comparability. University-cluster
sensitivity intervals are wider than program-cluster intervals. Percentile stability is
measured using the realised cutoff, so it explains errors after the fact and cannot select a
method in advance. No 2027 forecast is produced.
"""

TECHNICAL_NOTES = """\
The app reads precomputed, read-only exports from `data/app/`; it does not retrain models or
recompute metrics, confidence intervals, percentiles, or regressions. RQ1 evaluates 2023–2026
(n=144); RQ3 evaluates 2024–2026 (n=108). RQ2 year and combination summaries use their
exported sample sizes.

Notebook-only subgroup estimates, candidate-pool summaries, and sensitivity details in the
conclusions are drawn from notebooks 7a–7c and are not stored in `data/app/`. They are
presented as retrospective analysis, not as values recalculated by the app.
"""

CONCLUSIONS = {
    "RQ1 — Notebook 7a": """\
For RQ1 (2023–2026, n=144), PM has the lowest MAE (0.814; B2 0.833; B1 0.875), but **is
not shown to be more accurate than simply reusing last year's cutoff**: the difference is
small and not statistically significant. It
is not worse either: no comparison favours a baseline. PM looks better in two specific
situations: (1) when a school **changes its scoring formula**, where PM handles the change
automatically (exploratory: 5 rows, 2 universities), and (2) when the cutoff **keeps its
percentile rank**, where PM is clearly best. When the percentile moves (for example because
the candidate pool changes, as in 2025), PM is the worst of the three. Percentile stability
explains where PM wins, but it cannot be known before the cutoff is published.
""",
    "RQ2 — Notebook 7b": """\
**By year.** PM's MAE is highest in 2025 (0.984, against 0.68–0.70 in 2023–2024) and falls
to 0.891 in 2026. B1 also rises sharply in 2025 (0.994) and rises again to 1.056 in 2026.
PM − B1 is negative in all four years (−0.01 to −0.16), but every yearly 95% bootstrap CI
includes 0, the widest in 2025 (−0.30 to 0.28). Year by year, there is not enough evidence
that PM is more accurate than B1.

*Note on C00, 2026.* The two Sư phạm Ngữ văn C00 rows of HCMUE and HNUE have cutoffs above
the top score in the distribution, so their actual percentiles are clamped at the edge of
the table. PM misses them by −2.09 and −1.70 points. Per decision 6 in `docs/methodology.md`, both rows stay in
the main MAE and are left out of MAE_p only. Dropping them for comparison (n = 34), the 2026
MAE is 0.832 for PM and 1.090 for B1, so PM's MAE still falls from 2025 to 2026.

**Candidate pools by combination.** In 2025 the number of candidates with a full score for
every combination fell sharply; B00 fell most (from 342,291 to 44,964, |ΔlogN| = 2.03). The
mean score (base formula) of all five combinations shown fell, while the top-10% threshold
of A00 and B00 rose, so the gap between the mean and the top-10% threshold widened. The
standard deviation and interquartile range show that A00, A01, B00 and C00 spread out, not
just shifted: from 2024 to 2025 the SD rose from 3.38 to 4.34 (A00), 3.35 to 3.62 (A01),
2.98 to 4.51 (B00) and 3.47 to 4.27 (C00), and the IQR from 4.65 to 6.50, 4.65 to 5.25,
4.15 to 6.90 and 4.75 to 6.40. D01 is the exception: its distribution narrowed (SD 3.62 to
2.91, IQR 5.10 to 4.00). Keeping the old-curriculum (ct2006) candidates hardly changes the
2025 |ΔlogN|: A00 0.73 vs 0.75, B00 1.99 vs 2.03, C00 0.82 vs 0.86, D01 0.94 vs 0.95. The
order of the combinations is unchanged and the 2025 break remains, so the break is not
caused by excluding ct2006; this check does not tell us what causes it.

**By combination, 2025.** The 36 main rows fall into 4 combinations (A00: 20 programs, D01:
8, B00: 6, C00: 2). PM misses most on B00 (MAE 2.06) and only 0.55 on D01. B1 shows a
different pattern: D01 1.57, B00 1.34. The slope of MAE on |ΔlogN| (weighted by number of
programs) is +0.98 for PM across the four combinations and flips to −1.67 without B00; for
B1 it is +0.46, and +4.24 without B00. PM's slope therefore depends entirely on B00, and
without B00 the other three combinations span only 0.19 in |ΔlogN|, so −1.67 is unstable
too. Only the 2025 slopes are interpreted: in 2023, 2024 and 2026 the four combinations
differ by less than 0.05 in |ΔlogN| (`x_range` in `rq2_regression.csv`), so the slope
swings with small changes in MAE (e.g. −29.3 for B1 in 2024). With only four points (three
without B00) this is a description, not statistical evidence. The data suggest that the
new exam structure (B00 now only includes candidates who chose both Chemistry and Biology)
may have made PM worse for the combination whose candidate pool changed most, but no
causal claim is made.

**Combination and field overlap (limitation).** Subject combinations and fields are closely
tied in this sample: in 2025 all six B00 programs are in Sức khỏe and both C00 programs in
Sư phạm. Two nursing programs (Điều dưỡng, ĐH Y Hà Nội and ĐH Y Dược TP.HCM) account for
the largest PM errors (3.00 and 4.12 points); without them PM's B00 MAE falls from 2.06 to
1.31. The association between changes in candidate numbers and forecast accuracy may
therefore also reflect field-specific demand shocks, such as changing demand for healthcare
programs, which the data cannot separate.
""",
    "RQ3 — Notebook 7c": """\
**Overall.** Hybrid has the lowest MAE of the five methods (0.841 vs 0.852 for PM), but the
difference is small and its CI includes zero. For RQ3 (2024–2026, n=108), MAE is 0.841 for
Hybrid, 0.852 for PM, 0.898 for B2, 0.925 for B1, and 0.965 for Ridge. Hybrid − PM =
−0.011 [−0.073, 0.050], so ML
correction is **not shown** to improve PM. Ridge alone has a higher MAE than PM (0.965) and
underpredicts, but Ridge − PM = +0.113 [−0.032, 0.245] also includes zero. Ridge − Hybrid =
+0.124 [0.001, 0.233] with programs as clusters: the CI lies just above zero, so by the
decision rule (Methodology 7.1) Hybrid is more accurate than Ridge. This result is
**sensitive to the clustering level**: resampling the 12 universities instead (sensitivity
check) widens the CI to [−0.050, 0.263], which includes zero. The evidence that correcting
PM works better than learning from scratch is therefore weak. Hybrid's gain over PM is about
1.3% (0.011 points). B2 has the highest share of forecasts within ±0.5 (43.5%, against
39.8% PM and 38.0% Hybrid).

**Year pattern.** Hybrid is worse than PM in 2024 and better in 2025, which drives its
overall advantage. Both ML methods have their highest MAE in 2025, a year with formula
changes.

**Interpretation.** A learned model that does not clearly outperform PM is still
informative: the limited improvement from Hybrid suggests that the additional features
provide little incremental predictive value beyond percentile mapping under the current
modelling framework. It does not show that PM has captured all the information in the score
distribution: the small training sample, the regularisation and the linear form may also
limit what Ridge and Hybrid can learn. Given the small training sample (71 to 140 rows) and
the grid-edge alpha in two test years, these results are interpreted cautiously.
""",
}

GLOSSARY = {
    "MAE": "Mean absolute error on the 30-point score scale.",
    "within ±0.5": "Share of forecasts whose absolute score error is at most 0.5 points.",
    "MAE_p": "Mean absolute percentile error, excluding clamped actual percentiles.",
    "bias": "Mean forecast error (`pred_30 − actual_30`); positive means overprediction.",
    "PM": (
        "Percentile Mapping: transfer the previous cutoff's percentile to the current score "
        "distribution."
    ),
    "CI": "Confidence interval; here, the reported interval comes from a cluster bootstrap.",
    "p_upper": (
        "Upper-tail mid-rank percentile: the share of candidates scoring above the score plus "
        "half the share scoring exactly that score; scores between two levels are linearly "
        "interpolated."
    ),
    "|ΔlogN|": "Absolute change in the log candidate count between consecutive years.",
}
