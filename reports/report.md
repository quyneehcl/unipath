<!-- title-start -->

# UniPath Vietnam: Forecasting University Admission Cutoffs with Percentile Mapping

**Final Report**

*Submitted in partial fulfillment of the*\
*requirements for the course*

**DATA2010 Data Science Programming**

*by*

| Group 6 | Student ID |
|:---|:---|
| Nguyen Minh Quyen | V202502105 |
| Huynh Le Hoang Ngoc | V202502957 |
| Le Hai Ngoc | V202502204 |
| Pham Thao Linh | V202502127 |
| Nguyen Hoang Minh Tri | V202502318 |

![VinUniversity logo](figures/vinuni_logo.png)

**COLLEGE OF ENGINEERING AND COMPUTER SCIENCE**

**VINUNIVERSITY**

**December, 2026**

Code and data: <https://github.com/quyneehcl/unipath>\
Live app: <https://group6-dsprog.streamlit.app/>

<!-- title-end -->

<!-- box-start -->

**Summary**

Can last year's admission cutoff be carried to a new year through its position in the national score distribution? We test this idea, Percentile Mapping (PM), on 36 programs at 12 Vietnamese universities.

- **RQ1. PM against past cutoffs, 2023–2026.** PM has the lowest mean absolute error (0.814 points, against 0.833 and 0.875 for two baselines), but the differences are not statistically significant.
- **RQ2. The 2025 exam reform.** Errors rose for both PM and last year's cutoff. PM failed most where the candidate pool changed most.
- **RQ3. Machine learning, 2024–2026.** A learned correction of PM lowers the error only slightly (0.841 against 0.852), also without statistical significance.

<!-- box-end -->

<!-- pagebreak -->

## 1. Introduction

Each year about one million students sit Vietnam's National High School Graduation Examination. After scores are released, they rank university programs before the admission cutoffs (*điểm chuẩn*) are announced, and many use last year's cutoff as a guide. This can mislead: exam difficulty and score distributions change, so the same score can mean a different level of competitiveness in another year. UniPath Vietnam tests whether forecasts that account for these changes are more accurate. It forecasts cutoffs in exam points, not any student's chance of admission. The method we study, Percentile Mapping (PM), asks where last year's cutoff stood among all candidates and finds the score at the same position this year. The results can also be explored program by program in a Streamlit app, which is the project's working pilot (`streamlit run app/webapp.py`).

We combine two datasets for 2021–2026 (Table 1). Exam scores come from a public GitHub repository [1]. It is not an official Ministry release, so we compared candidate counts and means with published figures. Our group collected the cutoffs from university announcements and admission news sites, with a source link for every row.

**Table 1.** Datasets.

| | Exam scores | Admission cutoffs |
|:----------------|:----------------------------------|:--------------------------------------------------|
| Size | 6,436,348 candidates, 28 columns after cleaning | 247 rows: 36 programs, 12 universities, 6 fields |
| One row | One candidate in one year | One program and year (more if combinations have different cutoffs) |
| Main variables | Score in each subject (0–10), exam round, curriculum | Cutoff, scale (30 or 40), subject combination, score formula, certificate policy (`flag_cert`), offset between combinations |
| Used for | Score distribution of each combination | Forecast target and last year's position |

A *combination* is the set of three subjects used for admission, such as A00 (Maths, Physics, Chemistry), B00 (Maths, Chemistry, Biology), C00 (Literature, History, Geography) or D01 (Maths, Literature, English). The data have three main limits:

- **Applicants are not observed.** Candidates with a full combination score are only a proxy for the people who apply to a program.
- **Priority points are missing.** Some candidates receive extra points for their region or background, which can lift a cutoff above what exam scores suggest.
- **Rules change.** Schools change formulas, scales and certificate policies, and in 2025 the exam itself changed. We record these changes in the data and test how much they matter.

We ask three questions:

- **RQ1.** Is PM more accurate than forecasts based on past cutoffs?
- **RQ2.** How did forecast accuracy change around the 2025 exam reform, and how were these changes associated with shifts in each combination's candidate pool?
- **RQ3.** Does machine learning improve the forecasts, and which approach works best?

## 2. Methods Overview

**Timing.** A forecast for year *t* is made after that year's exam scores are released but before its cutoffs are announced. It may use the year-*t* score distribution and earlier cutoffs, but never a year-*t* cutoff.

**Percentile Mapping** assumes that a cutoff keeps its position in the national score distribution of its combination. The position of a cutoff $C$ is its upper-tail mid-rank percentile, and the forecast is the score at the same position this year:

$$p_t(C) = P(X_t > C) + \tfrac{1}{2} P(X_t = C), \qquad \hat{C}_t = p_t^{-1}(p_{t-1}(C_{t-1}))$$

Here $X_t$ is a candidate's score under that year's admission formula, without priority points. Scores are discrete, so we interpolate linearly between score levels in both directions; a cutoff outside the observed range is placed at its edge. For example, if last year's cutoff had a percentile of 8%, PM forecasts the score with a percentile of 8% this year. Because each year uses its own formula, PM needs no adjustment when a school changes subject weights or scale.

**Other methods.** **B1** is last year's cutoff and **B2** the mean of the last two, rescaled if the maximum score changed. **Ridge** regression predicts the change in cutoff from ten features: last year's cutoff and percentile, the changes in the distribution's median and top-10% threshold, and six field indicators. **Hybrid** adds the PM forecast as an eleventh feature and predicts the residual (actual cutoff minus PM forecast), which is then added to the PM forecast. Both train on main rows from 2022 to *t* − 1. Rows whose formula changed are left out of training but kept in the evaluation. The penalty is chosen by leave-one-year-out cross-validation inside the training years. A fold may validate on an earlier year than it trains on, but the test year is never used.

**Evaluation.** We test on 2023–2026 for RQ1 and RQ2 (n = 144) and 2024–2026 for RQ3 (n = 108), because 2023 leaves only one training year. Each program counts once a year, through its main combination, since other cutoffs are offsets from it. Error is forecast minus actual on the 30-point scale. We report the mean absolute error (MAE, primary), the share of forecasts within ±0.5 points, bias (mean error), and MAE_p, the mean absolute error in percentile terms (0–1). MAE_p leaves out two 2026 rows whose cutoffs exceed the highest exam score.

Rows of one program are not independent, so confidence intervals (CIs) come from a paired cluster bootstrap: we resample the 36 programs and use the same draw for every method, with 2,000 resamples for RQ1 and RQ3 and 5,000 within each test year for RQ2. One method counts as more accurate only if the 95% CI of the MAE difference excludes zero. As a sensitivity check we resample the 12 universities instead, because programs at one school may share the same admission policy. Results by year, field or combination rest on few rows and are descriptive.

## 3. RQ1: Is Percentile Mapping More Accurate than Past Cutoffs?

### 3.1 Introduction

Reusing last year's cutoff costs nothing, so PM is worth its extra work only if it forecasts better. We test two hypotheses: **(H1)** PM has a lower error than both B1 and B2; **(H2)** PM's advantage is largest where the cutoff's percentile is stable. The analysis uses the 144 main rows of 2023–2026.

### 3.2 Approach

We compare MAE with paired CIs, because the same programs are forecast by every method. Two planned checks drop rows with certificate bonus points and the six 2026 rows that use composite scores. A third, added after we saw the results, drops the five rows whose formula changed. For H2 we group the 142 rows that have a valid percentile into terciles of the absolute percentile shift, $|p_t(C_t) - p_{t-1}(C_{t-1})|$. Before rounding, PM's signed percentile error equals the negative of the signed shift. The link is therefore partly mechanical: H2 shows when PM's assumption holds and is not separate evidence that PM works. We use a line chart to show changes over time and grouped bars to compare methods within each tercile. Results by field are reported without tests, because each field has only 24 rows.

### 3.3 Analysis

The tables are produced by `src/rq1.py` and explored in `notebooks/7a_rq1.ipynb`. The core of the bootstrap is:

```python
w = np.stack([np.bincount(rng.integers(0, 36, 36), minlength=36)
              for _ in range(2000)])
boot = (w @ sums) / (w @ counts)[:, None]   # same program draw for every method
lo, hi = np.quantile(boot[:, PM] - boot[:, B1], [0.025, 0.975])
```

**Table 2.** RQ1 accuracy, 2023–2026 (n = 144; n = 142 for MAE_p). Lowest MAE in bold.

<!-- table: rq1_overall -->

| Method | MAE | Within ±0.5 | MAE_p | Bias | PM − method in MAE [95% CI] | CI, university clusters |
|:---|---:|---:|---:|---:|---:|---:|
| B1 | 0.875 | 41.0% | 0.039 | −0.054 | −0.060 [−0.166, 0.046] | [−0.217, 0.078] |
| B2 | 0.833 | 42.4% | 0.034 | +0.053 | −0.019 [−0.133, 0.096] | [−0.191, 0.140] |
| PM | **0.814** | 45.8% | 0.036 | +0.030 | – | – |

<!-- /table -->

PM has the lowest MAE and the most forecasts within half a point (Table 2), but H1 is not supported. The differences, PM − B1 = −0.060 [−0.166, 0.046] and PM − B2 = −0.019 [−0.133, 0.096], are small and both CIs include zero, also with universities as clusters. In percentile terms the result is the same: −0.003 [−0.011, 0.004] against B1 and +0.002 [−0.006, 0.009] against B2.

**Table 3.** MAE and PM − baseline [95% CI] by subset (* check added after seeing the results).

<!-- table: rq1_robustness -->

| Rows used | n | B1 | B2 | PM | PM − B1 | PM − B2 |
|:---|---:|---:|---:|---:|---:|---:|
| All rows | 144 | 0.875 | 0.833 | **0.814** | −0.060 [−0.17, 0.05] | −0.019 [−0.13, 0.10] |
| Without certificate-bonus rows | 108 | 0.749 | 0.747 | **0.726** | −0.023 [−0.10, 0.06] | −0.021 [−0.11, 0.09] |
| Without 2026 composite scores | 138 | 0.875 | 0.852 | **0.839** | −0.036 [−0.15, 0.07] | −0.013 [−0.13, 0.11] |
| Without formula changes* | 139 | 0.833 | 0.817 | **0.815** | −0.018 [−0.11, 0.08] | −0.002 [−0.11, 0.11] |

<!-- /table -->

PM keeps the lowest MAE in every subset, but no CI excludes zero (Table 3). The last row shows where much of its lead comes from. When three programs moved from a 40- to a 30-point scale in 2025 and two changed subject weights in 2026, PM's MAE was 0.788, against 2.026 for B1 and 1.284 for B2. PM uses each year's own formula, while the baselines only rescale the old cutoff.

![Left: line chart of MAE by test year for B1, B2 and PM. Right: bar chart of MAE by tercile of percentile shift.](figures/report_fig1.png)

**Figure 1.** RQ1. (a) MAE by test year, n = 36 per year. (b) MAE by tercile of the absolute percentile shift, n = 47, 47 and 48.

No method is best every year (Figure 1a): B2 leads in 2023 and 2026, PM in 2024 and 2025. H2 is supported (Figure 1b). In the stable tercile PM's MAE is 0.295, about 45% below B1 (0.547) and B2 (0.538); in the unstable tercile it is the highest, 1.460 against 1.380 and 1.183. PM's error rises with the size of the shift (Spearman ρ = 0.76 [0.69, 0.82]), and its advantage shrinks, with ρ = −0.28 [−0.44, −0.12] against B1 and −0.32 [−0.46, −0.17] against B2.

The pattern is not only an effect of a cutoff's height. Stable cutoffs are mostly near the top of the distribution, but within each band of cutoff position PM still beats B1 in 68–78% of the more stable half and in only 29–48% of the less stable half.

**Table 4.** MAE by field, 2023–2026 (24 rows per field: 6 programs × 4 years). Lowest in bold.

<!-- table: rq1_field -->

| Field | B1 | B2 | PM |
|:---|---:|---:|---:|
| Information Technology | 0.626 | 0.658 | **0.564** |
| Business | 0.535 | **0.506** | 0.856 |
| Engineering | 1.115 | **0.985** | 1.020 |
| Languages | 1.363 | 1.439 | **0.942** |
| Education | 0.767 | 0.730 | **0.662** |
| Health | 0.842 | **0.681** | 0.843 |

<!-- /table -->

The ranking also varies by field (Table 4). PM is best in Information Technology, Education and Languages, and B2 in Business, Engineering and Health. PM's largest gain over B2 is in Languages (0.50 points), the field that holds all five formula-change rows. Its largest loss is in Business (0.35 points).

### 3.4 Discussion

**Answer: not shown.** PM has the lowest error, but the lead is too small to separate from chance.

In our sample PM's MAE is slightly lower than that of last year's cutoff, but the evidence is not enough to establish a reliable advantage. PM may help when a school changes its formula, but this rests on five rows from two universities and is exploratory. PM fails when competition for a program moves against the national pool. In 2025, for example, the National Economics University kept its three A00 cutoffs within 0.4 points of 2024, although 1.5 to 2.0 times as many candidates scored above them. Holding cutoffs in points is the opposite of what PM assumes and helps explain the result in Business.

This cannot be used to choose a method in advance, because the shift is known only after the cutoff is published. Last year's shift does not help: in the third of rows that were most stable the year before, PM's MAE is 0.596, against 0.566 for B1 and 0.569 for B2.

Three limitations matter most:

- **Low power.** With 36 programs the power is low, so "no significant difference" does not mean the methods are equal; a small real advantage for PM fits inside the intervals.
- **Selected sample.** The sample holds competitive programs at large universities with complete data, and less competitive programs may behave differently.
- **One version of PM.** We tested only one version of PM. Keeping the *number* of candidates above the cutoff, rather than their share, would account for changes in the size of the pool and remains untested.

## 4. RQ2: Forecast Accuracy around the 2025 Reform

### 4.1 Introduction

In 2025 two changes began together: a new exam with two compulsory and two elective subjects [2], which changes who has a full score in each combination, and new rules on converting cutoffs between admission methods and combinations [3]. "The reform" here means the whole package. It is a stress test for PM, which relies on comparable distributions, while B1 ignores them. We use the B1 and PM forecasts for 2023–2026 and the number and spread of candidates in each combination.

### 4.2 Approach

We measure the change in a combination's pool by |Δlog N|, the absolute value of $\log(N_t / N_{t-1})$, which treats halving and doubling alike, and by the standard deviation (SD) of scores. We then compare MAE by year and, within 2025, by combination. The 36 programs fall into only four main combinations, and programs in one combination share the same |Δlog N|, so a program-level regression would overstate the independent information. We therefore fit the slope on four combination-level points, weighted by number of programs, and report it as description, without p-values. We draw the pools on a log scale, so equal distances mean equal ratios. Comparisons within 2025 describe how errors vary across combinations, but differences in admission policy and program characteristics may also contribute.

### 4.3 Analysis

The tables come from `src/rq2_reform.py`; `notebooks/7b_rq2.ipynb` holds further checks. The slope is fitted on combinations, not programs:

```python
bc = rows.groupby(["year", "combo_group", "method"]).agg(
    n=("abs_err", "size"), abs_dlogN=("abs_dlogN", "mean"),
    MAE=("abs_err", "mean")).reset_index()
# g: the four combinations of one year and method
slope, _ = np.polyfit(g["abs_dlogN"], g["MAE"], 1, w=np.sqrt(g["n"]))
```

**Table 5.** Accuracy by test year (n = 36 per year; 5,000 bootstrap draws of programs).

<!-- table: rq2_year -->

| Year | MAE, B1 | MAE, PM | Within ±0.5, B1 | Within ±0.5, PM | PM − B1 in MAE [95% CI] |
|:---|---:|---:|---:|---:|---:|
| 2023 | 0.725 | 0.701 | 58.3% | 63.9% | −0.024 [−0.15, 0.10] |
| 2024 | 0.724 | 0.681 | 47.2% | 50.0% | −0.043 [−0.18, 0.09] |
| 2025 | 0.994 | 0.984 | 33.3% | 30.6% | −0.010 [−0.30, 0.28] |
| 2026 | 1.056 | 0.891 | 25.0% | 38.9% | −0.165 [−0.40, 0.07] |

<!-- /table -->

Both methods got worse in 2025 (Table 5). MAE rose by 45% for PM and by 37% for B1. In 2026 PM partly recovered, while B1 worsened again. PM has a lower MAE than B1 in every year, but all four CIs include zero.

**Table 6.** The 2025 break: candidate pools, and MAE (bias) in 2025, by main combination.

<!-- table: rq2_combo -->

| Combination | Programs | Candidates, 2024 → 2025 | Abs. Δlog N | SD of scores | B1 | PM |
|:---|---:|---:|---:|---:|---:|---:|
| A00 | 20 | 343,800 → 162,200 | 0.75 | 3.38 → 4.34 | 0.69 (−0.66) | 0.87 (−0.10) |
| C00 | 2 | 704,008 → 297,377 | 0.86 | 3.47 → 4.27 | 0.65 (+0.18) | 0.63 (−0.12) |
| D01 | 8 | 902,723 → 350,654 | 0.95 | 3.62 → 2.91 | 1.57 (+1.57) | 0.55 (+0.27) |
| B00 | 6 | 342,291 → 44,964 | 2.03 | 2.98 → 4.51 | 1.34 (+1.34) | 2.06 (+2.06) |

<!-- /table -->

Every pool shrank by more than half in 2025, and B00 fell to 13% of its 2024 size (Figure 2a); in the other test years |Δlog N| stayed below 0.08. Scores spread out in A00, B00 and C00 but narrowed in D01 (Table 6). The two methods failed in different places (Figure 2b). PM was worst on B00, where it forecast too high for all six programs. B1 was worst on D01, where cutoffs fell with the distribution and PM followed them.

![Left: line chart of candidates per combination from 2021 to 2026 on a log scale, with a sharp fall in 2025. Right: bar chart of MAE in 2025 by combination for B1 and PM.](figures/report_fig2.png)

**Figure 2.** RQ2. (a) Candidates with a full score in each combination. (b) MAE in 2025 by main combination, ordered by the size of the pool change.

Across the four combinations MAE rises with |Δlog N|, with slopes of +0.98 for PM and +0.46 for B1. Without B00 the slopes become −1.67 and +4.24, so PM's pattern depends on that one combination. We do not read slopes for other years, because the four values of |Δlog N| then differ by less than 0.05.

One data decision could have affected these results. About 22,000 candidates who followed the old curriculum sat a separate exam in 2025, and we exclude them from the distributions. Keeping them changes |Δlog N| by at most 0.04 and PM's 2025 MAE only from 0.984 to 0.986, so the break in 2025 is not caused by this choice.

### 4.4 Discussion

**Answer: both methods got worse in 2025, and PM failed most where the pool changed most.** PM's error fell again once both years used the new exam.

The combinations suggest why. In D01 the distribution mainly moved down, which is the case PM is built for. In B00 the pool changed its *composition*: it now holds only candidates who chose both Chemistry and Biology. Its top-10% threshold rose from 24.25 to 24.75, so keeping the 2024 percentile gave forecasts that were too high. In practice, forecasts for a combination whose pool changes this much should be flagged as less reliable. B1 fails in the opposite case: it carries last year's points forward even when the whole distribution moves, which may be why it got worse again in 2026.

This is a signal, not causal evidence. The exam and the conversion rules changed together, so their effects on the overall error cannot be separated. Combinations also overlap with fields: all six B00 programs are in Health. Two Nursing programs have the largest errors (3.00 and 4.12 points), and without them PM's B00 MAE falls from 2.06 to 1.31, so demand for particular programs may explain part of the pattern. Only one later year is available to show recovery. In that year two C00 cutoffs exceeded the highest exam score, and without them PM's 2026 MAE is 0.83.

## 5. RQ3: Does Machine Learning Improve the Forecasts?

### 5.1 Introduction

PM uses one piece of information, last year's percentile. A model could also learn from the shift in the distribution and from the field. We test whether learning adds value in two ways: **(H1)** Hybrid, which corrects PM, has a lower error than PM; **(H2)** Ridge, which works without PM, has a lower error than PM. The analysis uses the ten or eleven features of Section 2 and 108 test rows from 2024–2026.

### 5.2 Approach

We chose Ridge because the features are strongly correlated and the training sets hold only 71, 107 and 140 rows; tree-based models would easily overfit at this size. Predicting a *change* or an *error*, rather than the cutoff itself, lets a heavily penalized model fall back to its base forecast (last year's cutoff for Ridge, PM for Hybrid) plus a constant. All five methods are scored on the same rows. A forest plot shows both sets of CIs, and a line chart shows whether a method's gain holds in every year.

### 5.3 Analysis

The forecasts come from `src/models.py` and the comparison from `src/rq3_7c.py` and `notebooks/7c_rq3.ipynb`. Scaling is refitted inside every fold, so no information leaks from the validation year:

```python
pipe = Pipeline([("sc", StandardScaler()), ("r", Ridge())])
gs = GridSearchCV(pipe, {"r__alpha": np.logspace(-3, 3, 13)},
                  cv=LeaveOneGroupOut(), scoring="neg_mean_absolute_error")
gs.fit(tr[X_cols], tr[y_col], groups=tr["year"])   # tr: years before the test year
```

**Table 7.** RQ3 accuracy, 2024–2026 (n = 108; n = 106 for MAE_p). Lowest MAE in bold.

<!-- table: rq3_overall -->

| Method | MAE | Within ±0.5 | MAE_p | Bias |
|:---|---:|---:|---:|---:|
| B1 | 0.925 | 35.2% | 0.038 | −0.034 |
| B2 | 0.898 | 43.5% | 0.037 | −0.047 |
| PM | 0.852 | 39.8% | 0.033 | +0.125 |
| Ridge | 0.965 | 25.9% | 0.036 | −0.308 |
| Hybrid | **0.841** | 38.0% | 0.033 | −0.082 |

<!-- /table -->

Hybrid has the lowest MAE and Ridge the highest (Table 7). Neither hypothesis is supported (Figure 3a). Hybrid − PM is −0.011 [−0.073, 0.050], a gain of about 1%, and Ridge − PM is +0.113 [−0.032, 0.245]. Only Ridge − Hybrid, +0.124 [0.001, 0.233], excludes zero, and it no longer does when universities are resampled: [−0.050, 0.263]. The evidence that correcting PM beats learning without it is therefore weak. B2, not a learned model, is most often within half a point (43.5%, against 39.8% for PM and 38.0% for Hybrid).

**Table 8.** MAE (bias) by test year. Lowest MAE in bold.

<!-- table: rq3_year -->

| Year | B1 | B2 | PM | Ridge | Hybrid |
|:---|---:|---:|---:|---:|---:|
| 2024 | 0.724 (−0.18) | 0.837 (−0.24) | **0.681** (+0.18) | 0.926 (−0.55) | 0.754 (−0.13) |
| 2025 | 0.994 (+0.22) | 1.019 (+0.13) | 0.984 (+0.34) | 1.028 (−0.13) | **0.891** (+0.05) |
| 2026 | 1.056 (−0.14) | **0.839** (−0.03) | 0.891 (−0.15) | 0.941 (−0.25) | 0.877 (−0.17) |

<!-- /table -->

![Left: forest plot of paired MAE differences with program and university cluster intervals. Right: line chart of MAE by test year for five methods.](figures/report_fig3.png)

**Figure 3.** RQ3. (a) Paired differences in MAE; negative values favor the first method. (b) MAE by test year, n = 36 per year.

Hybrid's lead comes mainly from 2025 (Table 8), when it removed most of PM's upward bias. In 2024 it made the bias smaller but the MAE larger, and in 2026 the two are nearly equal. Ridge forecast too low on average in every year, most of all in 2024. The share of forecasts within ±0.5 points gives no single winner either: PM leads in 2024 (50.0%) and B2 in 2025 and 2026 (44.4% in both, against 41.7% for Hybrid).

The result also depends on the rows used. Without certificate-bonus rows PM is better (0.739 against 0.788 for Hybrid); without the 2026 composite scores Hybrid is better (0.858 against 0.888). Because the sign changes with the subset, Hybrid's small lead is not robust. On the five formula-change rows, which were never used for training, PM has an MAE of 0.788, Hybrid 0.874 and Ridge 1.290.

By field (Table A2 in the Appendix), Hybrid is better than PM in four of six fields, but by less than 0.01 in Languages and Health. In Business both PM (1.073) and Hybrid (0.996) have more than twice the error of B2 (0.443): correcting PM does not repair it where its assumption fails.

### 5.4 Discussion

**Answer: not shown.** Correcting PM gains about 1%, and learning without PM does worse on average.

The fitted models suggest why. For 2024 and 2025 cross-validation chose the largest penalty in the grid (α = 1,000), so every coefficient is below 0.05 and both models are close to "base forecast plus a constant". That constant was negative, because cutoffs had on average fallen below the base forecasts in training. It happened to offset PM's overprediction in 2025, but it is not a pattern we can expect to repeat. For 2026 Ridge chose the smallest penalty instead. This instability reflects two to four training years, and a wider grid did not change the MAE noticeably. The coefficients should not be read as feature importance, since last year's cutoff and its percentile are strongly correlated.

This does not show that PM uses all the information in the distribution, only that these features add little within a linear model and 140 rows or fewer. Cutoffs also depend on policy decisions and applicant behavior that our features do not measure, and with 12 universities the sensitivity intervals are themselves uncertain.

## 6. Conclusion

- **RQ1.** PM had the lowest MAE in 2023–2026 (0.814 against 0.833 for B2 and 0.875 for B1), but it is not shown to be more accurate. It was clearly the best method where a cutoff kept its percentile and the worst where it did not, which is known only afterwards.
- **RQ2.** Errors rose for both methods in 2025. PM failed most on B00, whose pool changed most, and partly recovered in 2026.
- **RQ3.** Hybrid had the lowest MAE in 2024–2026 (0.841 against 0.852 for PM), but the gain is small and uncertain, and Ridge alone had the highest.

Across the three questions, percentile stability emerges as an important condition for PM's accuracy. When a cutoff keeps its relative position, PM performs well without any training. The features and linear models tested here give little evidence that departures from this can be anticipated reliably.

In practice, PM is best used beside last year's cutoff, not instead of it, with extra caution when a combination's candidate pool changes sharply. It may help most when a school changes its formula, though our evidence for this is only five rows.

The findings are limited by 36 competitive programs, by using all exam takers as a proxy for applicants, and by priority points, certificates and composite scores that move cutoffs apart from exam scores. The next steps are to add more programs and years, to collect enrollment quotas and application numbers, and to test mapping by candidate rank as well as by percentile.

## 7. Data Science Lifecycle Reflection

**Problem.** We fixed the forecast timing first: after scores, before cutoffs. This prevented leakage in every later step.

**Collection.** We entered 247 cutoffs by hand with a source link for each, and downloaded about 6.4 million score records, which stay off GitHub for privacy. The main lesson was that cutoffs are not fully comparable between years, so we recorded formulas, scales, certificate rules and offsets.

**Processing.** `clean_cutoffs.py` gives each program a fixed ID, checks every formula and flags changes. `clean_scores.py` removes candidate numbers and compares counts with Ministry figures. `build_percentiles.py` builds one distribution per year, combination and formula.

**Exploration.** Seeing the pools collapse in 2025 led to RQ2. Finding cutoffs set as offsets of others led us to score one row per program and year.

**Modeling and evaluation.** All methods write forecasts in one format and are scored on identical rows. Stricter evaluation changed our conclusions: PM's lead was not significant, a p-value of 0.0007 came from treating dependent rows as independent, and Hybrid's advantage over Ridge was no longer significant with universities as clusters.

**Deployment.** The Streamlit app shows a fixed export of these results by program and by question, with warnings on rows that need care. This report is rebuilt by one command, `python reports/generate_report.py`, which also checks the main quoted statistics against the results.

**Reflection.** Most effort went into collection and cleaning, not modeling. Millions of score records still gave only 36 program clusters to learn from and to test on. Next time we would record admission rules in a structured form from the start, cover more programs, and agree on evaluation rules before modeling.

<!-- end-main -->
<!-- pagebreak -->

## Team Contribution Statement

Group 6 has five members and no single team leader. Tasks were assigned by a group vote and divided by pipeline step, mostly on separate branches merged into `main` through pull requests.

| Member (GitHub author name) | Role | Main responsibilities |
|:----------------------------|:--------------------|:----------------------------------------------------|
| Nguyen Minh Quyen (`quyneehcl`) | Repository, modeling | Repository setup, decision log and deadline tracker; score distributions and PM; Ridge; RQ2; university-level bootstrap |
| Huynh Le Hoang Ngoc (`hlhngoc`) | PM, evaluation, app backend | Score distributions and PM; evaluation script; app data export; Methods Overview and lifecycle reflection |
| Le Hai Ngoc (`caravat`) | Machine learning | Baselines; distribution features and Hybrid; RQ1 and RQ3 analysis |
| Pham Thao Linh (`Pham Thao Linh`) | Evaluation, app frontend | Baselines; backtesting and robustness checks; RQ2 analysis; Streamlit frontend and its tests |
| Nguyen Hoang Minh Tri (`Nguyễn Hoàng Minh Trí`) | Data cleaning, RQ1 | Original project idea and data sources; cleaning of cutoffs and exam scores; RQ1 and RQ3 analysis |

**Shared work.** Every member entered and checked cutoffs for two or three universities:

| Member | Universities |
|:----------------------------|:------------------------------------------------------------------------|
| Nguyen Minh Quyen | Hanoi University of Science and Technology; HCMC University of Technology and Education |
| Huynh Le Hoang Ngoc | Hanoi Medical University; University of Medicine and Pharmacy at HCMC |
| Le Hai Ngoc | Hanoi National University of Education; HCMC University of Education; VNU University of Languages and International Studies |
| Pham Thao Linh | National Economics University; University of Finance – Marketing; HCMC Open University |
| Nguyen Hoang Minh Tri | VNU University of Engineering and Technology; VNU-HCM University of Science |

**Issues.** All five members have commits in the repository. Some files were committed by a teammate during review and merging, so the author of a commit is not always the only author of the work.

<!-- pagebreak -->

## Individual Reflections

### Nguyen Minh Quyen

I created and managed our GitHub repository: folder structure, branches and pull requests, and keeping raw candidate data out of Git. I also kept the decision log and deadline tracker. Technically, I co-built the score distributions and Percentile Mapping with Hoang Ngoc, the Ridge and Hybrid models with Hai Ngoc, and the RQ2 analysis with Thao Linh. Before submission, I re-ran the pipeline, checked each output independently, and added a university-level bootstrap as a sensitivity check.

My biggest challenge was RQ2. My first regression gave p = 0.0007, but the 36 programs came from only four subject combinations, so the rows were not independent; removing B00 even flipped the slope. I moved the analysis to combination level and reported it descriptively. In Ridge, alpha often hit the grid boundary. Widening the grid barely changed the error, so I recorded it as a limitation of having only two or three training years.

I learned to distrust a significant result until the unit of analysis is right, and that agreed file names and conventions are what let five people's code connect. Next time, I would settle the unit of analysis and the evaluation rules before anyone runs a model, so that we do not have to redo an analysis late.

### Huynh Le Hoang Ngoc

In this project, I built the Percentile Mapping (PM) forecasts with Minh Quyen, co-led the evaluation with Thao Linh, developed the web app backend and requirements, and wrote the Methods Overview and lifecycle reflection.

For me, the hardest part was that my work sat in the middle of the pipeline: the baselines, ML models and app all depended on PM. Whenever a group decision changed, I had to revise my code and check that everything downstream still matched. This showed me how much the team needed shared rules, so I started documenting our decisions and adding checks that flag broken rules. The results were also a personal lesson. Having built PM, I hoped it would clearly beat the baselines. It had the lowest observed MAE, but the evidence was not strong enough to show it was better, and I had to accept that and report it honestly.

I learned that careful evaluation matters as much as modeling, and that an honest "inconclusive" is still a useful result. I also learned that teamwork depends on clear communication as much as good code, since our biggest delays came from decisions that existed only in chat. Next time, I will push for shared evaluation rules before modeling starts and record each decision with its reason as soon as it is made.

<!-- pagebreak -->

### Le Hai Ngoc

On UniPath Vietnam, my main job was the Hybrid Ridge part of the forecasting pipeline. I built the features that describe how the score distribution shifts from one year to the next, so the model can tell how this year's competition differs from last year's. I also converted the ML forecasts back to each program's own scale and measured their errors the same way as for the other methods, so the comparison is fair. I checked that the test set was complete, with no missing values and errors in the right direction, and put the ML step together so its results are produced in one run. I also prepared explanations of the core ideas (percentile mapping, the main-row rule, values outside the table) for the report and presentation.

The hardest part was making sure every piece used the same conventions. A small mismatch in rounding or sign would have made the methods look different when they weren't. The results also taught me to read a model critically. In the two earlier test years, the model basically learned a fixed downward adjustment rather than a real pattern, so I had to say that openly instead of overselling it.

Next time, I would write the shared conventions for rounding, signs and scales as automatic checks at the start, instead of finding mismatches after the forecasts were made.

### Pham Thao Linh

I contributed to three areas: the baseline models, the evaluation (backtesting, robustness checks and RQ2), and the Streamlit frontend of the UniPath app.

My biggest challenge was turning analytical requirements and design ideas into reliable software. The baselines and RQ2 taught me the importance of a rigorous evaluation pipeline, but the frontend was more demanding. It made me responsible for UI design, application logic and the presentation of results. The interface had to be clear and also reflect the analysis accurately, which took continuous debugging and testing to keep it consistent with the backend.

I gained a broader understanding of what delivering a data science project involves. I used to associate data science mainly with building and evaluating models. This project showed me that results become valuable only when they are implemented reliably and communicated well. I also got better at breaking down complex problems, troubleshooting unfamiliar code, and working iteratively rather than expecting a first version to be perfect. Most importantly, I learned to look at a problem from both an analytical and a user's perspective.

Next time, I would agree on the exact format of the exported results with the backend before building the interface, and test it with real users earlier.

<!-- pagebreak -->

### Nguyen Hoang Minh Tri

I cleaned the exam scores and cutoffs, standardized the score formula of each program, and compared Percentile Mapping with the baselines to answer RQ1. As the project grew from my idea, I was also responsible for choosing data sources that fit our topic.

One challenge was accounting for everything that can change a cutoff, including frequent policy changes. Checking each change against its source took considerable effort, and many became edge cases in the cleaning step, with flags for certificates and formula changes. We therefore chose fewer programs with information we could verify over a larger but less reliable dataset.

Another challenge was that cutoffs were not always comparable between years. Our first robustness checks did not account for formula changes. We noticed this only after seeing that PM did much better on those rows (MAE 0.79, against 2.03 for B1 and 1.28 for B2). Dropping them left PM's MAE almost unchanged but lowered both baselines', which suggests, as a hypothesis, that PM has an advantage when a formula changes.

Besides learning to work on an end-to-end project through GitHub and Google Docs, I learned to report the true results even when they differ from the initial hypothesis. Next time, I would run integrity checks regularly from the first cleaning step, so that problems like the formula changes are found before the evaluation.

<!-- pagebreak -->

## References

[1] sdgedfegw. *du-lieu-diem-thi* [National high-school exam scores, 2021–2026; dataset]. GitHub. <https://github.com/sdgedfegw/du-lieu-diem-thi>

[2] Ministry of Education and Training of Vietnam. (2023). *Decision 4068/QĐ-BGDĐT* approving the plan for the high-school graduation exam from 2025. 28 November 2023.

[3] Ministry of Education and Training of Vietnam. (2025). *Circular 06/2025/TT-BGDĐT* amending the regulations on university admission. 19 March 2025.

The source of every admission cutoff is linked in `data/cutoffs/cutoffs_raw.xlsx`, and the sources of the Ministry statistics used for checking are in `data/reference/`.

<!-- pagebreak -->

## Appendix

**Table A1.** Universities and programs in the sample (three programs each).

| Field | Hanoi | Ho Chi Minh City | Programs |
|:---|:---|:---|:---|
| Information Technology | VNU University of Engineering and Technology | VNU-HCM University of Science | Three computing programs at each university |
| Engineering | Hanoi University of Science and Technology | HCMC University of Technology and Education | Electrical, mechanical, and electronics and telecommunications engineering |
| Business | National Economics University | University of Finance – Marketing | Business Administration, Marketing, Accounting |
| Education | Hanoi National University of Education | HCMC University of Education | Teacher education in Maths, Literature, English |
| Health | Hanoi Medical University | University of Medicine and Pharmacy at HCMC | Medicine, Dentistry, Nursing |
| Languages | VNU University of Languages and International Studies | HCMC Open University | English, Chinese, Japanese |

**Table A2.** MAE by field, 2024–2026 (18 rows per field: 6 programs × 3 years). Lowest in bold. With so few rows these results are descriptive.

<!-- table: rq3_field -->

| Field | B1 | B2 | PM | Ridge | Hybrid |
|:---|---:|---:|---:|---:|---:|
| Information Technology | 0.635 | 0.674 | 0.596 | 0.757 | **0.564** |
| Business | 0.586 | **0.443** | 1.073 | 0.684 | 0.996 |
| Engineering | 0.851 | 1.029 | **0.613** | 0.919 | 0.626 |
| Languages | 1.728 | 1.709 | 1.180 | 1.510 | **1.177** |
| Education | 0.872 | 0.867 | **0.756** | 1.066 | 0.795 |
| Health | 0.877 | **0.667** | 0.895 | 0.853 | 0.888 |

<!-- /table -->

**Table A3.** Share of forecasts within ±0.5 points by test year, 2024–2026 (n = 36 per year).

<!-- table: rq3_within -->

| Year | B1 | B2 | PM | Ridge | Hybrid |
|:---|---:|---:|---:|---:|---:|
| 2024 | 47.2% | 41.7% | 50.0% | 22.2% | 30.6% |
| 2025 | 33.3% | 44.4% | 30.6% | 30.6% | 41.7% |
| 2026 | 25.0% | 44.4% | 38.9% | 25.0% | 41.7% |

<!-- /table -->

With 36 forecasts per year, one forecast is worth about 2.8 percentage points.

<!-- pagebreak -->

## Bonus: Interactive Deployment

We turned the project into an interactive web app and deployed it on Streamlit Community Cloud. It is public, runs in a browser and needs no installation or login: <https://group6-dsprog.streamlit.app/>.

**What users can do.** The app has four tabs.

- **Overview** explains how PM works and gives the main answer to each question.
- **Explore a program** lets users choose a university, program, year and, where cutoffs differ, a subject combination. It then compares each method's forecast with the actual cutoff and warns about rows that need care, such as formula changes.
- **Results** shows interactive charts for RQ1, RQ2 and RQ3. A "Technical details" switch adds full metric tables, confidence intervals and robustness checks.
- **Method & notes** describes the methods, terms and limitations.

![The Explore a program tab of the UniPath Vietnam app](figures/app_program_tab.png)

**Figure B1.** The "Explore a program" tab of the app.

**How it was built.** `src/export_app.py` exports the final results to `data/app/`, and the app only reads these files. It never retrains a model or recomputes a metric, so its numbers match this report, and no candidate-level data are published. The app checks each file when loading it and shows a message if one is missing or invalid.

**Testing and deployment.** The repository has 122 automated tests for the app, which GitHub Actions runs on every push and pull request. The app is deployed from the `main` branch with pinned package versions. To run it locally:

```bash
pip install -r app/requirements.txt
streamlit run app/webapp.py
```

<!-- end-report -->
