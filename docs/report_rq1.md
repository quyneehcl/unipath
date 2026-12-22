# 3. RQ1 – Is PM more accurate than raw-score baselines?

Draft for report section 3 (Minh Trí, 20/12/2026). Numbers come from `reports/rq1_*.csv`
(`src/rq1.py`) and `notebooks/7a_rq1.ipynb`. Figures: `rq1_forest.png`, `rq1_mae_by_year.png`,
`rq1_stability.png`.

## 3.1 Introduction

Percentile Mapping (PM) forecasts this year's cutoff by assuming the cutoff keeps last year's
position in the score distribution of its combination. RQ1 asks whether this makes PM more accurate
than two raw-score baselines that ignore the distribution: B1 (last year's cutoff) and B2 (the mean of
the last two years' cutoffs). It also asks whether PM's accuracy depends on how stable a program's
cutoff is in percentile terms. The answer matters for advising: if PM is not clearly better, simply
reusing last year's cutoff is a cheaper forecast.

## 3.2 Approach

All three methods are scored on the same 144 rows: 36 programs from 12 universities in 6 fields, test
years 2023–2026, main combination only. Each forecast for year t uses data up to t − 1 only.
Errors are err_30 = forecast − actual on the 30-point scale. The primary metric is MAE; we also report
the share of forecasts within ±0.5 points, bias, and MAE_p, the mean absolute error in percentile
terms. MAE_p uses 142 rows, because 2 actual cutoffs lie above the top exam score and have no
percentile.

We compare PM with each baseline by the difference in MAE. Its 95% CI comes from a paired cluster
bootstrap that resamples the 36 programs (2,000 resamples, seed 2010), keeping all years of a program
together. Following Methodology 7.1, PM counts as more accurate only if the whole CI lies below 0.
Results by year and by field are descriptive (36 and 24 rows), with no significance claims. Two
pre-planned robustness checks drop the rows with certificate bonus points (flag_cert = 2) and the 6
composite-score rows of 2026. To study stability we use p_shift, the change in the cutoff's percentile
from t − 1 to t. PM's percentile error equals −p_shift by construction, so this analysis explains
where PM's errors come from; it is not separate evidence.

## 3.3 Analysis

**Overall accuracy (Figure `rq1_forest.png`).** PM has the lowest MAE: 0.814 points against 0.833 for
B2 and 0.875 for B1. It also has the most forecasts within ±0.5 points (45.8% against 42.4% and
41.0%). The differences are small and their CIs include 0: PM − B1 = −0.060 [−0.166, 0.046] and
PM − B2 = −0.019 [−0.133, 0.096]. In percentile terms B2 is slightly ahead (MAE_p 0.034 against 0.036
for PM and 0.039 for B1), and neither difference is significant: PM − B1 = −0.003 [−0.011, 0.004],
PM − B2 = +0.002 [−0.006, 0.009]. Resampling the 12 universities instead of the 36 programs widens the
MAE intervals and leaves the conclusion unchanged.

**By year (Figure `rq1_mae_by_year.png`).** No method is best every year. B2 has the lowest MAE in 2023
(0.638) and 2026 (0.839), PM in 2024 (0.681) and 2025 (0.984). Every method gets worse in 2025, the
first year of the reformed exam: MAE rises by 0.18 to 0.30 points. PM recovers in 2026 (0.891),
while B1 keeps getting worse (1.056).

**Robustness.** PM keeps the lowest MAE when the certificate-bonus rows are dropped (0.726 against 0.749
for B1 and 0.747 for B2, n = 108) and when the 2026 composite rows are dropped (0.839 against 0.875 and
0.852, n = 138). No CI lies below 0 in either check. An added check, not pre-planned, shows where
PM's small lead comes from. On the 5 rows where a school changed its scoring formula (ĐH Ngoại ngữ 2025,
ĐH Mở TP.HCM 2026), PM's MAE is 0.788 against 2.026 for B1 and 1.284 for B2. Without them PM's lead
almost disappears: PM − B1 = −0.018 [−0.113, 0.078] and PM − B2 = −0.002 [−0.109, 0.108].

**By field.** PM is ahead of both baselines in CNTT, Sư phạm and Ngôn ngữ and behind both in Kinh
doanh. Ngôn ngữ is PM's largest gain (PM − B2 = −0.50), driven by the formula-change rows. Kinh doanh is
its largest loss (+0.35): in 2025 NEU and UFM kept their cutoffs in points while their positions in the
A00 distribution moved, which is the opposite of PM's assumption.

**Percentile stability (Figure `rq1_stability.png`).** PM's error grows with |p_shift| (Spearman
rho 0.76 [0.69, 0.82]). PM transfers the previous year's percentile, so the association between
absolute percentile shifts and PM errors is partly mechanical. We use it to diagnose when the
assumption holds. The current year's shift is only observable once the cutoff is announced. Where the percentile barely moved (bottom third, |p_shift| ≤ 0.37 percentile
points), PM's MAE is 0.295 against 0.547 for B1 and 0.538 for B2, and PM is closer than either
baseline in 79% of rows. Where it moved most (top third, |p_shift| ≥ 2.35), PM is the worst method
(1.460 against 1.380 and 1.183) and wins only 38% of rows. PM's advantage over each baseline also
shrinks as |p_shift| grows (rho −0.28 [−0.44, −0.12] against B1 and −0.32 [−0.46, −0.17] against
B2). This is not only an effect of position: stable cutoffs are mostly near the top, but within each
position band PM wins 68–78% of the more stable half against B1 and 29–48% of the less stable half.
Stability cannot be known in advance, however. Sorting programs by last year's |p_shift| does not
separate PM's wins from its losses: in the "stable" third PM's MAE is 0.596 against 0.566 for B1 and
0.569 for B2.

## 3.4 Discussion

PM is not shown to be more accurate than reusing last year's cutoff. It has the lowest average error,
but the gap is small, not significant, and mostly due to 5 rows where a school changed its formula.
In those cases PM adjusts automatically because it maps through each year's own distribution, while
the baselines carry over a cutoff on the old formula. This is a potential advantage, not an established
one: the check was added after seeing the results and rests on 5 rows from 2 universities in one field.

PM works when its assumption holds. When a cutoff keeps its percentile, PM is clearly the most
accurate method. When the percentile moves, PM is the least accurate. This happened often in 2025,
when the reform shrank the candidate pools sharply (A00 from about 344,000 to 162,000 candidates) and
some schools held their cutoffs in points instead. Because the percentile shift is measured with the
realised cutoff and last year's shift does not predict it, an advisor cannot tell in advance which
programs PM will forecast well.

Limitations: 36 programs and 4 test years give low power, so "not significant" means no difference was
detected, not that the methods are equal. Certificate-bonus rows exist only in 2025–2026, so their
effect cannot be separated from the reform. The programs are selective programs at 12 large
universities with complete 2021–2026 data, so the results may not carry over to other institutions.
