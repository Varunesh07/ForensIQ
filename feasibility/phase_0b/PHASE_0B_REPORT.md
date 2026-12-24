# ForensIQ India | Phase 0B

## Decision

**Continue with a supervised analyst review pilot. Defer automated deployment.** Five ratios support a short, interpretable list of financial questions. They cannot determine whether a filing was misread, an event changed the business or an unusual pattern deserves escalation. Resolve source conflicts first. Retain directional statistical screening, show robust and two-sided context, and use a separate weak-cash diagnostic. Keep Isolation Forest experimental. There is no validated financial misconduct outcome or calibrated probability here.

All tables below are calculated from the original B5 unless labelled otherwise. References name the script in scripts/ and its output in this directory. Evidence from issuer filings is separated from model outputs. The PAT correction is an after-the-fact diagnostic and played no part in selection.

## Data and financial meaning

[base.py](scripts/base.py) records prior files and hashes in [prior_sources.csv](prior_sources.csv). [Dataset configurations](dataset_configurations.csv) and [exclusions](exclusions.csv) audit unique symbol, standalone basis and fiscal end year, feature flags, completeness and sensitivity removals. All five sources have unique keys and no infinite feature values. A has 3,394 rows but only 2,030 complete six-feature rows. Its broader quality criteria make it inventory only. B5 has 1,082 complete rows from 335 companies. C5 drops 38 rows with explicit later-source exposure in the selected features, leaving 1,044. B6 and C6 contain 683 and 644 respectively. Excluding review_scope gives 1,068, 1,032, 674 and 635 in the same order. Broader raw quality flags can still exist in C. No filling or tail clipping was applied.

[Matrix](matrix.csv) joins prior field quality values in INR crore. Sales and asset growth equal current divided by preceding fiscal value less one. Net margin divides annual PAT by operating sales. Cash yield divides operating cash by closing assets. Accruals divide PAT less operating cash by average opening and closing assets. All five reproduce on every B5 row. This establishes arithmetic consistency only. Closing assets can depress cash yield after capital raises. Annual PAT includes non-operating and potentially discontinued items. High accruals can reflect working capital timing.

[eda.py](scripts/eda.py) produces [statistics](descriptive_statistics.csv), [denominator checks](denominators.csv), [relationships](financial_relationships.csv), [context](financial_context.csv), [industry](industry_distributions.csv), [year](fy_end_year_distributions.csv) and [company](company_coverage.csv) tables.

* Median sales growth, margin, asset growth, cash yield and accruals are 10.00%, 9.60%, 10.67%, 10.13% and −1.88%. No denominator is nonpositive. Three current and three lagged sales values are below 0.1% of closing assets. DBREALTY FY2020 has just ₹0.4593 crore operating sales and a ₹145.6327 crore loss. The resulting −317.08 ratio illustrates denominator risk. Across the 14 scope reviews the mean margin is −18.11. Removing them changes the overall mean from −12.92% to +10.65% with little median change. Never interpret those tails as Gaussian likelihoods.
* Absolute exceptional items above 5% of assets are a descriptive sensitivity in 25 rows. Their median margin is 10.48% versus 8.70% for the other 603 populated rows. Missing exceptional amounts in 454 rows stay unknown. For Valor Estate FY2024, directors report ₹88,654.80 lakh other income against ₹872.49 lakh operating sales ([filing p19](https://nsearchives.nseindia.com/annual_reports/AR_26084_DBREALTY_2023_2024_06092024212930.pdf#page=19)). A 91.87 margin ratio cannot be read as ordinary operating performance.
* Margin and cash yield have Spearman 0.269 versus Pearson 0.032. Profitable companies tend to generate more cash by rank but a linear fit is fragile. Cash yield and accruals have Spearman −0.514, partly mechanical because cash is subtracted. Margin and accruals share profit and correlate 0.369 by rank. Sales and asset growth have rank correlation 0.382. These are pooled associations with repeated issuers.
* Median sales growth moves from about 1% in FY2021 to 23.5% in FY2022. Calendar shifts and changing composition weaken static comparisons. Capital Goods contributes 213 rows and spans distinct business models. Only one firm has nine observations and 78 have one. Avoid extrapolating a long individual history.

[Histograms](figures/histograms.png) use asinh for visibility. [Boxplots](figures/boxplots.png) and [joint plots](figures/joint.png) retain tails on symmetric log axes. See also [heatmaps](figures/correlations.png) and [annual trends](figures/trends.png).

## Independent checks and correction sensitivity

[Selection](verification_selection.csv) was fixed before ranking. Its hash is tested in [test_phase.py](scripts/test_phase.py). The 26 purposive observations cover four asset quartiles, multiple industries and years, 19 legacy manual and seven pass rows, four with later exposure and four scope reviews. Adjacent years reuse some source cells. Prior correction issuers were excluded.

[verify.py](scripts/verify.py) and [verification_sample.csv](verification_sample.csv) record six checks per observation, including prior sales and assets from their own fiscal editions. Of 156 comparisons, **127 matched, one differed and 28 remain unverified**. Sixteen observations have all six matches. These are counts of checks, with repeated cells and targeted selection. They cannot estimate population accuracy. The [evidence manifest](evidence_manifest.csv) links filings, local PDF hashes, failures and indexed extracts. PDF pages are one-based. Divisors for lakh, million and crore are 100, 10 and 1. Matching allows half the last printed unit plus floating point tolerance. Some evidence comes from full-year audited results, directors' summaries or statement notes. Indexed lines were transcribed separately in [web.json](evidence/web.json) when local downloads failed. They have weaker provenance than archived PDFs. HTTP 403/406, certificate errors, timeouts, unrelated documents and unconfirmed lines are left visible. A failed download can coexist with a successful alternate check. Dataset page hints are not verification page numbers.

* [ITC FY2025 p159](https://nsearchives.nseindia.com/annual_reports/AR_26624_ITC_2024_2025_A_27062025150548.pdf#page=159) shows continuing profit ₹20,091.85 crore and discontinued profit ₹15,103.76 crore. The legacy manual row uses only the latter. Total PAT is ₹35,195.61 crore. A separate [targeted follow-up](targeted_followup.csv) found the FY2026 legacy pass row records zero against [₹20,286.42 crore on line 14](https://nsearchives.nseindia.com/corporate/ITC_21052026154027_Results.pdf#page=4). Neither scope nor repair filtering alone protects against this kind of error.
* [workflow.py](scripts/workflow.py) writes [B5_PAT_v1.csv](B5_PAT_v1.csv) and [correction_effect.csv](correction_effect.csv). Only those two PAT values change, with affected ratios recomputed. Both are test rows. FY2025 margin changes from 20.35% to 47.41%, accruals from −1.92% to 21.53%, directional Z rank from 421 to 54 and forest rank from 256 to 30. FY2026 forest rank moves from 118 to 238. The revised FY2025 ratio still mixes total earnings and continuing sales. Hold both cases for scope review.
* [Comparatives](comparatives.csv) keep later disclosures separate. ITC FY2025 growth moves from 5.89% to 10.32% using the comparative. Tech Mahindra FY2025 sales growth moves from 5.98% to 4.49% using its restated prior year. Netweb FY2026 changed inventory costing from FIFO to weighted average retrospectively ([note 4 p9](https://www.netwebindia.com/investors/board-meeting/2025-26/Q4/Netweb_Q4_Results.pdf#page=9)). Its asset expansion remains large. The Valor Estate opening balance difference remains unresolved. Do not overwrite earlier editions with subsequent comparatives.

## Experimental contract

[models.py](scripts/models.py), [experiment.py](scripts/experiment.py) and [split ledger](evaluation_splits.csv) define the experiment. Chronological training FY2018–22, validation FY2023 and test FY2024–26 contain 432, 131 and 519 rows. Nested company GroupShuffleSplit with seed 19027 gives 655, 167 and 260 with no issuer overlap. Group testing assesses unseen issuers across mixed dates. Reference groups, scales, regressions and forests use training rows only. Validation chooses within-family screens by synthetic average precision (AP), cash predictor by real RMSE and each cutoff by maximum mean synthetic F1 among control quantiles 80, 90, 95, 97.5 and 99%. The grouped results also show the same named methods for comparison. Test leaders were not substituted. Chronology is retrospective. Publication dates, vintage histories, universe selection and subsequent corrections prevent point-in-time claims.

* Z uses the sample standard deviation. Modified Z uses median and 1.4826 MAD. Degenerate robust scales fall back to IQR/1.349 then one. Zero conventional dispersion also uses one. IQR scores measure distance beyond the quartiles in IQR units with robust fallback. Empirical scores center smoothed midranks on zero. Compare maximum and mean of absolute deviations or positive parts oriented toward high growth, margin and accruals and low cash. This direction favors the injected scenarios and may miss heavy losses.
* Industry and company scores use local robust deviations. Require 25 training observations and eight issuers per industry or four rows per firm. Sparse groups and degenerate local scales fall back to pooled references. [Context](reference_context.csv) shows local support on 288 and 42 temporal test rows respectively. No grouped test firm has its own training history. These are broad industry references across years.
* Cash models predict OCF/assets from margin and both growth rates. No cash or accrual predictor enters. Compare median, raw OLS, signed OLS, Huber and ridge with fixed penalty 5 for shrinkage. Signed predictors use asinh of ratio divided by training robust scale and then training standardization. Negative residuals indicate weak cash. Rank by expected less actual or absolute error.
* Isolation Forest uses negative score_samples, 128 trees, 128 samples and all features by default. Compare raw, affine standardization, signed asinh, industry deviations, 64 trees, 64 samples, 80% feature subsets, seeds 29 and 73 and single omissions. No contamination-based prevalence claim is made.


## Controlled detection results

[Injected inputs](synthetic_inputs.csv) preserve ratio identities. For each partition, scenario, level and three seed offsets, independently select held-out rows with probability 0.12. Use a multiplier w of 0.02, 0.06 or 0.15 times uniform jitter from 0.85 to 1.15. A denotes original assets. All five ratios are recomputed. Liquidity stays fixed. No artificial row enters training.

| Intervention | Input change | Direct ratio effects |
|---|---|---|
| Profit | PAT + wA | margin and accruals rise |
| Cash | CFO − wA | cash yield falls, accruals rise |
| Expansion | assets × (1+3w) | growth rises, cash and accrual denominators change |
| Accrual | PAT + 0.65wA and CFO − 0.65wA | margin, cash yield, accruals |
| Joint | sales × (1+w), assets × (1+1.5w), PAT + 0.45wA, CFO − 0.5wA | all five |
| Prior sales | prior sales divided by (1+4w) | sales growth only, a baseline distortion |

These are input perturbations, without complete balancing journal entries or propagated future years. Each of 54 trials compares injected copies to all unchanged held-out rows, including their originals. Controls may already be unusual. AP and ROC use grouped ties. Top K metrics allocate fractional boundary ties, while real lists break ties by input order. Metrics are equal-weight trial means. They measure **synthetic detection only**.

[Model comparison](model_comparison.csv), [per-trial results](synthetic_anomaly_results.csv) and [scenario means](by_scenario.csv) from experiment.py and compare.py support this chronological B5 test summary.

| Screen | AP | ROC AUC | Precision | Recall | F1 | P@20 | R@20 | Unchanged rows flagged |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Directional Z mean | .229 | .704 | .196 | .499 | .281 | .252 | .082 | 118 |
| Directional MAD mean | .218 | .704 | .213 | .447 | .288 | .219 | .072 | 96 |
| Signed forest | .207 | .677 | .200 | .300 | .239 | .233 | .076 | 67 |
| Huber weak cash | .196 | .629 | .166 | .386 | .231 | .242 | .079 | 113 |

The validation APs for Z and forest were .269 and .246. On unseen firms the four methods in table order reach .216, .205, .205 and .203 AP. A threshold that flags 118 of 519 real observations would put substantial pressure on reviewers. Use a defined review capacity and record outcomes before setting operational thresholds.

**Statistics.** Robust methods do not consistently win. [Statistical results](statistical_model_results.csv) give two-sided maximum AP .196 for Z and .200 for MAD. Directional maxima reach .238 for Z and .232 for empirical tails. Directional industry and history means achieve .218 and .224. Peer adjustment helps little over pooled MAD. A peer forest reaches .209 versus .201 raw. Retain industry descriptions when support exists and avoid within-sector equivalence claims.

**Cash prediction.** [Regression results](regression_results.csv) and [residuals](residuals.csv) show limited predictive strength. Median, OLS, Huber and ridge temporal RMSE are .1006, .1012, .0964 and .0965. Huber MAE is .0620 versus .0628 for the median. Validation R² is .006, temporal test .082 and issuer test .093. Huber test residuals span −.136 to +.126 between the 5th and 95th percentiles. Absolute residual versus fitted rank correlation is .193 and .333 in the two tests. This suggests uneven dispersion. A single cutoff can concentrate alerts at some fitted values. [Residual plot](figures/residuals.png). Avoid causal interpretations and precise forecasts.

**Which methods add information?** [Scenario chart](figures/scenarios.png) shows limited separation at small amplitudes. On large cash shocks Huber reaches .600 AP versus .502 for Z. On large accrual and joint shifts Z reaches .506 and .475. MAD beats Z on large expansion (.340 versus .282), profit (.343 versus .311) and isolated sales shifts (.278 versus .170). Forest reaches .159 on medium joint shifts versus .204 for Z. Across three such trials, at 20 reviews per trial it finds 14 of 175 injected copies versus 12 for Z, gaining three and losing one. Only two forest hits lie outside the union of the four directional global statistical mean lists. At validation thresholds it adds zero over Z in these trials. Huber adds six and loses eight at 20. These are repeated trials, with unequal control burdens at tuned cutoffs. See [complementarity](complementarity.csv) and [unique hits](incremental_top20.csv). Occasional complementary alerts support separate review lenses. No evidence supports averaging these scores or claiming reliable subtle multivariate detection.

[Cluster bootstrap](bootstrap.csv) resamples test issuers 200 times with replacement, preserving all their rows and copies within a draw. Conditional paired AP difference intervals (2.5th–97.5th percentiles) versus Z are −.024 to +.001 for MAD, −.040 to −.007 for forest and −.050 to −.021 for Huber. These fixed-fit percentile ranges omit training, selection and scenario-design uncertainty. Resampling duplicates and changing prevalence can shift bootstrap AP means. Use original point estimates above.

## Stability and feature decisions

[Forest results](isolation_forest_results.csv), [ablations](feature_ablation.csv), [ranking stability](ranking_stability.csv) and [matched comparisons](paired_results.csv) distinguish model changes from changes in which rows are scored.

* Affine scaling preserves raw ranks. Signed compression changes splits and retains 16 of 20 top rows. Alternate seeds each retain 18. Smaller tree count, sample size and feature subsets yield AP .194, .203 and .202. These modest changes matter near a shortlist boundary.
* Starting from raw AP .201, removing sales growth, margin, asset growth, cash yield or accruals gives .203, .211, .199, .216 and .178. Top-20 overlaps are 17, 13, 15, 16 and 17. Accruals help on a design that often moves cash and earnings apart. Cash yield overlaps mechanically but is indispensable to interpreting the gap. Keep all five for analysis. There is no stable basis here for declaring an optimal ML subset.
* On identical B6 keys, adding liquidity reduces signed AP from .203 to .186 and raw AP from .207 to .176. C6 signed AP falls from .215 to .197. Liquidity was never shocked, so this is limited evidence about liquidity events. Its coverage cost and current results favor an optional contextual field.
* On 501 common B5/C5 test keys, separate training changes signed AP from .211 to .215 and Z from .233 to .235. Forest rank correlation is .980 with 18 shared top-20 entries. Z retains 19. Removing scope reviews leaves 512 common test rows. Signed AP changes from .215 to .205, Z stays near .234, yet Z retains only 15 top-20 entries. Similar averages can conceal material changes for an individual issuer.

## Real alerts and the analyst workflow

[cases.py](scripts/cases.py) samples three cases each from shared, Z-only, signed-forest-only, weak-cash-only and seeded lower-ranked strata. Exclusivity refers only to those three temporal top-20 lists. Controls rank below position 260 on all three. Excluding correction and verification issuers prevents case reuse. There are 15 observations from 14 issuers because two Netweb years occur in the same stratum. [Full held-out ranks](real_anomaly_rankings.csv) and [shortlists](top20.csv) include top-10 indicators for every method.

Initial notes in [masked review](evidence/masked_review.csv) used shuffled financial records without model labels. This was a single analyst process with visible company names and financial values. The [investigations](real_case_investigations.csv) retain initial classifications and subsequent findings after joining the key. [Cell checks](case_cells.csv) show 70 matches and 20 unresolved checks. Prior-year comparatives are allowed here and labelled separately from the frozen audit. Tips uses FY2025 comparatives only. Some E2E lines come from a later reproduction. Five cases show unusual reported values, four warrant targeted financial follow-up, one has a documented event and five remain inconclusive. No extraction error was confirmed in this selected set. The independent ITC finding illustrates why observation-level verification remains essential.

* Shared E2E FY2025 ranks first for Z. Assets rose from ₹255.24 crore to ₹2,580.74 crore. [Issuer notes 6–7](https://cms.e2enetworks.com/uploads/Outcome_of_Board_Meeting_17_04_2025_fb79e35a91.pdf#page=2) document two preferential issues totaling about ₹1,484.93 crore. [The balance sheet](https://nsearchives.nseindia.com/corporate/E2E_17042025135220_Signed_Outcome_17042025.pdf#page=3) supports expansion. Capital raising explains a substantial part, leaving a funding and deployment bridge to review.
* Weak-cash-only GRSE FY2024 reported ₹357.27 crore profit but −₹706.89 crore operating cash. Inventory absorbed ₹1,065.94 crore ([cash flow p150](https://grse.in/annual-reports/Annual_Report_2023_24_English.pdf#page=150)). Trace milestones and subsequent conversion before interpreting the gap. Z-only Sonata has negative cash in both disclosed years and a receivables build. Forest-only NMDC Steel combines rapid sales growth and a loss with positive cash. This is a useful different question from a one-sided weak-cash screen.
* A lower-ranked control, Uno Minda, has six agreeing lines but no independent normality label. Gokul Agro and LTM controls and Websol lack adequate statement evidence. A low score cannot certify a company.

[Statistical deviations](statistical_deviations.csv) preserve signed components. [Forest perturbations](forest_perturbations.csv) subtract the score after replacing one transformed value by its training median from the observed score. This probes model sensitivity and can break ratio identities. It does not identify a cause. [Workflow examples](virtual_workflow_examples.md) and [JSON](example_explanations.json) show original inputs, provenance, context, scores, residuals, sources and next checks for four cases. A false local-support flag means pooled fallback. A quality hold takes precedence over the scores.

## Reproduction and stopping point

From the workspace root using the isolated environment and [pinned versions](requirements.txt), run

~~~powershell
.\.venv\Scripts\python.exe -X utf8 feasibility/phase_0b/scripts/run.py
.\.venv\Scripts\python.exe -X utf8 feasibility/phase_0b/scripts/workflow.py ITC 2025
~~~

The runner uses prior local data and saved evidence. It replays manual transcriptions, not human judgment. It checks cached PDF hashes where present. For optional retrieval use scripts/fetch.py with one batch name (first, prior, real, extra or more) in a separate copy to preserve historical retrieval logs. pages.py and inspect_pdf.py assist PDF inspection. Web extracts have page links and transcribed facts but no binary hash. See [summary](summary.json), [artifact hashes](manifest.csv) and [tests](scripts/test_phase.py). Only chronological test years receive workflow scores. Training and validation years return evidence only.

Before deployment, audit profit subtotals and zero placeholders across issuers, version original and restated comparatives, verify reporting perimeter and dates, build narrower peer groups, collect independently adjudicated outcomes and measure precision at actual reviewer capacity on fresh periods. This phase stops at research artifacts and a local CLI.

