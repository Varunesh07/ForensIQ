# ForensIQ India • Phase 0C.2

## A. Executive summary

Keep simple statistical screening. Separate unusual working-capital movements from the general five-ratio ranking. Check profit scope, denominators and original filings before interpreting any score.

On the corrected chronological benchmark, maximum directional Z achieved average precision (AP) 0.236 and ROC-AUC 0.706. The empirical directional tail maximum had slightly lower AP (0.232), higher AUC (0.712) and better recall at 20. Signed Isolation Forest reached AP 0.207. No multivariate method reliably improved general detection. Turnover improved the cash regression, and targeted receivables and inventory residuals picked up the corresponding interventions.

The largest extension gain depended on the intervention mix. On the same 337 later working-capital observations, Z maximum gained 0.032 AP across eight scenarios and lost 0.030 across the six inherited scenarios. This argues for a separate working-capital question.

The original test period was already examined in Phase 0B. This is a reused, retrospective research benchmark. Injected copies are labelled by construction. Unchanged records can already be unusual. No measured quantity establishes misconduct, default probability or prospective accuracy.

## B. Financial feature engineering

### Data and configurations

All panels use standalone company-years. Fiscal years end in 2018–26. Phase 0B matrix.csv is F0. B5_PAT_v1 supplies F1 and the corrected 0C.1 extensions. Only ITC FY2025 and FY2026 PAT changed, from 15,103.76 to 35,195.61 and 0 to 20,286.42 crore. These post-investigation corrections include weaker indexed evidence for FY2026. They do not create a point-in-time dataset. All saved 0C.1 variants remain separate.

| Panel | Financial inputs | Rows / issuers | Time / grouped test | Screened rows |
|---|---|---:|---:|---:|
| F0 | Original sales growth, net margin, asset growth, CFO/assets, accruals | 1,082 / 335 | 519 / 260 | Unused |
| F1 | Corrected five | 1,082 / 335 | 519 / 260 | 1,032 |
| F2 | F1 + asset turnover and finance costs/sales | 1,056 / 329 | 509 / 256 | 1,001 |
| F3 | F1 + current ratio on liquidity panel | 683 / 238 | 354 / 188 | 635 |
| F4 | F1 + equity/assets on capital panel | 769 / 260 | 394 / 205 | 707 |
| F5 | F1 + receivables and inventory growth less sales growth | 664 / 234 | 337 / 162 | 579 |
| F6 | F2 + ROA and operating cash margin | 1,056 / 329 | 509 / 256 | 1,001 |

The five cover growth, profitability, cash generation and earnings quality. F2 tests operating efficiency and financial cost burden. F3 tests liquidity. F4 measures equity funding. F5 tests working capital. F6 deliberately repeats information. Membership requires finite eligible inputs, with original panel restrictions kept even when fewer features are used. F3–F5 therefore have narrower support than some individual features. Selection was financially specified from the existing dictionary and prior feasibility study. Training diagnostics do not drive test-specific changes.

See results/feature_selection.csv for all 26 measures, input names, eligibility, support and dimensions. results/feature_configurations.csv lists every inclusion and exclusion. Input availability and support are different. Among the 1,056 finance cost ratios, none has all inputs independently supported under inherited checks. The same applies to both F5 gaps and equity/assets. Four current ratios have full recorded support. The higher eligibility flag is a rule-based assessment. Source-supported cells can include manual transcriptions. No new independent verification was undertaken.

### Dependencies

For turnover T = sales / average assets, margin M = PAT / sales and cash margin C = CFO / sales, ROA = MT and accruals = (M − C)T. CFO / closing assets = CT × (1 + 1/(1 + asset growth))/2. Cash conversion = C/M for positive PAT. FCF margin = C − capex/sales with outflows expressed positively. Each working-capital gap subtracts sales growth from its balance growth. Seven observed-support identities were tested in results/exact_dependencies.csv. Nonlinear identities survive even with small Pearson correlation.

Training Spearman correlations include PBT margin versus net margin 0.986, ROE versus ROA 0.943, working capital/assets versus current ratio 0.931 and change in receivable days versus receivable gap 0.875. The gross ratios reuse sales, closing assets and prior balances. F2 raw linear VIF is about 401 for both margin and cost burden. F6 adds VIF above 100 for ROA and cash margin. Shared tiny sales can drive linear dependence. Treat these as instability diagnostics, not proof of economic equivalence.

PBT, ROE, cash conversion, multiple liquidity ratios and duplicate days measures remain context. FCF and capex require acquisition-scope checks. Inventory and receivables/assets require sector context. A positive margin can reflect exceptional income. Equity/assets cannot determine debt. Finance costs/sales cannot determine interest coverage. Keep all seven Phase 0C.1 unsupported measures withheld.

![Training correlations](figures/redundancy.png)

## C. Preprocessing and safeguards

Raw values remain available. Net margin ranges from about −317 to +91.87 as a fraction, finance costs/sales reaches 269.98, receivables growth 224, cash conversion 329.18 times and current ratio 51.70. Review operating scale and profit, comparative periods, maturity buckets and units before treating a tail as meaningful. No global winsorization or imputation was performed. Inputs inherit positive denominator and comparable-period checks. Screened variants remove explicit later-input flags, scope reviews and bases under 0.1% of closing assets, plus inherited panel screens. Zero placeholders and unobserved vintage problems may remain. The later column concerns the original core. Consult 0C.1 feature_checks for extension-specific exposure.

Preprocessing and distribution estimates use training only. Alternatives include mean/SD, median/IQR, signed log(1+|x|/0.1) followed by robust scaling, the archived asinh transform using training MAD scale, training 1st–99th percentile clipping, and training empirical percentiles. Constant divisors fall back to one or IQR. IF_signed retains the original asinh form. IF_log uses signed log. For IF_peer and Peer use training industry median/IQR with at least 25 rows and eight companies, falling back to pooled values on sparse or degenerate columns. Only 288/519 chronological observations have complete local support. Broad industry categories and calendar shifts limit interpretation.

On F1 chronological data, standard and robust affine IF each scored 0.201 AP, log 0.200, clipped 0.202, percentile 0.178, industry 0.204 and signed 0.207. Changing seed 19027 to 73 preserved 17 of 20 standard and robust alerts, 19 log, 19 clipped, 18 signed, 19 peer and 16 percentile. Stability improved in some representations without corresponding AP gains. Industry IF improved over log only on time, trailing signed on time and log on grouped data. The peer statistical mean also trailed pooled directional Z mean.

![Financial relationships](figures/relationships.png)

## D. Statistical and ML evaluation

### Design

Original saved assignments were reused with 432 training rows through FY2022, 131 FY2023 validation and 519 FY2024–26 test. The company split has 655/167/260 rows with disjoint symbols. It tests issuer transfer across years, not future forecasting. Financial features use reported current and prior inputs. Later comparative repairs, adjacent-year dependence and retrospective panel selection remain limitations. Both designs draw interventions on the full partition before filtering to common identifiers. No row can enter a different partition through filtering.

The six Phase 0B perturbations were reproduced on underlying inputs. For w = 0.02, 0.06 or 0.15 times uniform 0.85–1.15, profit adds w × assets to PAT, cash subtracts it from CFO, expansion multiplies assets by 1+3w, divergence moves PAT and CFO in opposite directions by 0.65w × assets, and joint changes sales and assets by factors 1+w and 1+1.5w while PAT rises by 0.45w × assets and CFO falls by 0.5w × assets. Prior sales divided by 1+4w represents a possible data error. F3 separately adds w × assets to current liabilities. F5 separately adds that amount to receivables or inventory, holding sales fixed. Model inputs are recalculated from balances. These simplified shocks do not balance all statement entries or propagate across all future years. The five-ratio controls cannot observe a pure current liability or working-capital reallocation.

Selection probability is 0.12 per record with three draws per severity and scenario. Seed 19027 plus 1000 validation or 2000 test, 100 × scenario index, 10 × severity index and trial. Original six give 54 trials, liquidity 63, working capital 72. All 3,286 original chronological injected input rows agree with Phase 0B. Every trial retains the original observations. Average precision, AUC, F1, precision and recall are unweighted trial means. The cutoff maximizes mean validation F1 over unchanged validation score quantiles 80, 90, 95, 97.5 and 99. Each design selects its own LOF and SVM options by validation AP. Prespecified benchmarks and sensitivity variants remain visible, including negative findings. The top descriptive test result is not a selection guarantee.

### Common F1 comparison

| Method | Time AP | Time AUC | Group AP | Time recall@20 |
|---|---:|---:|---:|---:|
| Random | .104 | .481 | .116 | .020 |
| Z maximum | .236 | .706 | .216 | .076 |
| Empirical tail maximum | .232 | .712 | .224 | .089 |
| Z mean | .229 | .704 | .216 | .082 |
| MAD mean | .218 | .704 | .205 | .072 |
| IQR mean | .218 | .704 | .205 | .073 |
| Two-sided Z maximum | .196 | .651 | .183 | .058 |
| Industry mean | .219 | .705 | .206 | .068 |
| Signed Isolation Forest | .207 | .677 | .205 | .076 |
| Log Isolation Forest | .200 | .671 | .210 | .074 |
| Selected novelty LOF | .186 | .668 | .171 | .061 |
| Selected RBF One-Class SVM | .173 | .647 | .193 | .052 |
| Three-component PCA | .163 | .619 | .159 | .044 |
| Huber weak cash | .196 | .629 | .203 | .079 |
| Ridge with turnover | .197 | .621 | .207 | .068 |

F0 reproduces Phase 0B mean Z, MAD, signed forest and Huber AP at .229, .218, .207 and .196. PAT corrections reduced Z maximum by .0014 and signed IF by about .0002. They matter at case level despite small changes in aggregate. Z mean led chronological validation (.269 AP). Z maximum led chronological test AP and Tail led grouped AP. Use all three views when interpreting outliers.

Directional scores retain positive deviations except for low CFO/assets, turnover, equity share, current ratio or operating cash margin. A high component asks for financial explanation. The two-sided comparator includes both tails. IQR scores measure distance beyond quartiles. Tail uses empirical midranks. F1 IF uses 128 trees and 128 samples. LOF novelty uses 15 or 35 neighbours. Validation selected 35 for time and 15 for firms. RBF SVM tested (nu, gamma) of (.05, scale), (.10, .10), (.05, .5) on log features and (.05, scale) on standardized features. Their chronological validation APs were .198, .192, .196 and .187. The grouped design chose standard scaling. Nu is a fitting assumption, not measured prevalence. PCA retains three components explaining 87.6% of F1 training variance. Squared errors can reflect deterministic geometry, scale and feature duplication.

![Model results](figures/performance.png)

### Matched contrasts

AP changes against corrected five-feature controls on exactly the same keys and shocks follow. F6 also has an F2 contrast. Each row has its own training population.

| Panel | Time Z max | Group Z max | Time signed IF | Group signed IF |
|---|---:|---:|---:|---:|
| F2 | −.006 | −.005 | −.020 | −.009 |
| F3 | −.001 | +.0004 | −.015 | −.015 |
| F4 | −.011 | −.008 | −.012 | +.0002 |
| F5 | +.032 | +.026 | −.003 | −.012 |
| F6 | −.031 | −.016 | −.022 | −.014 |

F6 versus F2 reduces time Z AP by .0255 and grouped by .0107. The log forest changes by −.0024 and +.0032 respectively. Redundancy harms this statistical aggregation more consistently than IF. Removing turnover from F2 restores about .006 time Z AP. Removing financing cost alone makes almost no Z difference. The F5 Z improvement persists on screened rows (+.037) but the screened and unscreened populations differ. Holding screened test keys constant, refitting on screened training alone changes F5 Z by −.014 and signed IF by −.006. Screening protects interpretability without guaranteeing stronger synthetic scores.

On F5, time Z AP moves from .229 to .261 across eight scenarios. Original six alone move from .269 to .239. Added shocks alone move from .109 to .329. The grouped counterparts change by −.028 and +.187. Signed IF gains .063 on the two additions while losing .025 on the original six. Liquidity shock AP is only .123 for Z. Low current ratios alone are a weak general screen.

![Matched panels](figures/ablation.png)

### Incremental value and relationships

Company-cluster resampling used 250 paired draws, keeping all observations and synthetic copies together by symbol and holding fitted scores fixed. Signed IF minus Z maximum AP has a time 95% percentile interval approximately [−.047, −.012] and grouped [−.033, +.012]. Tail minus Z maximum spans zero in both. These intervals exclude refitting and scenario-design uncertainty.

On time, the strongest multivariate evidence was limited to particular interventions. PCA reached .222 on expansion, slightly above Tail .219 but below IQR .232 and Ridge growth .407. Signed IF reached .227 on joint shocks versus Z mean .279. At moderate joint severity IF found six injected copies missed by both top-20 Z maximum and Tail across three time trials, and three on grouped trials. These are incremental discoveries at extra review cost. Grouped SVM profit AP .224 and PCA prior-sales AP .202 narrowly led those cases without a corresponding chronological lead.

![Scenario comparison](figures/types.png)

Cash models target CFO/closing assets from sales and asset growth and net margin. RidgePlus adds turnover. None uses cash margin, accruals or conversion. Asset, receivables and inventory growth use sales growth alone. OLS and Ridge use signed-log robust predictors, Ridge penalty 5. Huber cash uses the archived standardized asinh inputs. Median estimates have no predictors. The cash score reverses residual sign. Growth scores retain positive residuals. See regression_results.csv for MAE, RMSE, R² and residual quantiles and model_comparison.csv for detection.

Cash RidgePlus reduces F1 time MAE from median .0628 to .0561 and achieves R² .188 versus Huber .084. Its cash-only AP .348 barely exceeds median .338. Asset Ridge R² .026 also limits predictive interpretation. On F5, Huber receivables and inventory AP on their own shocks were .517 and .505 versus median .503 and .499. Corresponding R² was −.013 and .080. The targeted residuals have diagnostic value despite weak forecasts and small gains over simple baselines. These conditional APs cannot be compared with six-scenario averages.


As a stricter sensitivity, require a higher-eligible current asset subtotal and sufficient room for inventory plus trade receivables in both the original row and the injected copy. Of 688 chronological injections, 371 pass. On the same retained trials and controls, AP moves from .099 to .313 for Z and .103 to .161 for signed IF. On grouped data 190 of 326 pass, with Z .106 to .312 and signed IF .107 to .174. This necessary accounting constraint cannot verify other current asset components, cash funding or actual business plausibility. See working_capital_bounds.csv.

## E. Financial deterioration

Among 335 issuers, 236 have at least two consecutive eligible years, 140 at least three, 82 at least four and 50 at least five. A gap restarts the chain. Observations outside the panel are never filled. Historical availability differs from input availability because a lagged input may exist even when the entire prior company-year fails panel eligibility.

| Indicator | Prior consecutive years | Available rows / time test | Interpretation and use |
|---|---:|---:|---|
| Margin, cash yield and turnover drop | 1 | 609 / 332 | Previous minus current. Show direction after checking perimeter and sales |
| Current ratio drop | 1 | 364 / 210 | Check seasonality, current maturities and subtotal scope |
| Inventory plus receivables/assets increase | 1 | 405 / 219 | Balance burden, not a full operating cycle |
| Both CFO yields negative, both accruals positive | 1 | 609 / 332 | Separate indicators. Positive accruals can reflect normal timing |
| Consecutive cash declines | 1 | 609 / 332 | Backward count ending now. Coverage limits its maximum |
| Prior median minus current yield, fraction of past yields above current, median pairwise prior slope, prior EWMA minus current | 3 | 193 / 136 | Last three to five prior years, EWMA alpha .5. Descriptive context only |
| Consecutive threshold Z alerts | 1 scored | 233 / 233 | Both dates in time test. 25 pairs exceeded the validation cutoff twice |

Only 13 adjacent pairs show two negative cash yields. Positive accruals repeat on 138 pairs. These are overlapping observations. History status does not establish a decline in creditworthiness.

In a separate paired simulation on 233 eligible two-test-year windows, both CFO values fall by the same fraction of their respective closing assets. Nine trials use three levels and seeds 19027 + 900 + 10 × level + trial. The higher of the two yields must be low for the persistence score to be high. AP was .422 for persistence, .396 for current cash alone and .422 for current RidgePlus. Recall@20 was .295, .311 and .322 respectively. Use persistence as a badge with prior values, not a compulsory filter. The exercise is retrospective, with overlapping windows, no multi-year propagation beyond each pair and no real outcomes.

![Historical examples](figures/histories.png)

## F. Alert prioritization

The F1 mean Z validation threshold flags 119 of 519 unchanged rows versus 118 historically. Maximum Z flags 114, Tail 87 and signed IF 68. Actual reviewer capacity remains unknown. A practical research starting point is a 20-record queue ordered by empirical directional tail, with Z magnitude, cash residuals, persistence and source warnings alongside. At very small budgets tied empirical extremes require a documented tie-break. Prioritize the source question before financial interpretation.

| Tail budget | Unchanged records | Mean synthetic recall | Repeat issuer slots | Largest industry share |
|---|---:|---:|---:|---:|
| 5 | 5 | 1.69% | 0 | 20% |
| 10 | 10 | 4.53% | 0 | 20% |
| 20 | 20 | 8.93% | 0 | 20% |
| 50 | 50 | 17.14% | 9 | 20% |
| 5% | 26 | 12.06% | 1 | 15.4% |
| 10% | 52 | 19.79% | 10 | 19.2% |

Percentage slots scale separately in augmented pools. Z maximum shares 13 of 20 unchanged alerts with Tail, 10 with signed IF and eight with RidgePlus. Rank correlations are .839, .725 and .567 respectively. Scores are not averaged. A separate fixed-capacity sensitivity uses seeded ordering for boundary ties instead of fractional credit. Replacing five Tail slots with distinct signed IF alerts changed recall from .0900 to .0836 on time and .1287 to .1266 grouped. Replacing five with RidgePlus gave .0839 and .1290. The evidence does not justify a reserved ML quota. Real-review yield remains unknown. See alert_budget_analysis.csv, budget_by_type.csv, fixed_capacity.csv and persistence_budgets.csv.

![Review budgets](figures/budgets.png)

## G. Recommended prototype architecture

1. Hold records with source conflicts for reconciliation. Retain explicit later-source, scope, tiny denominator, unsupported input and zero flags. Distinguish missing history from stable history.
2. Use the five corrected ratios as the core research scenario. Show empirical tail priority and directional Z maximum with its raw components, plus mean Z for coordinated changes. Retain two-sided and robust views as context. Unusually high growth or profit is a question about scale and scope.
3. Show actual and expected cash generation with RidgePlus alongside a median reference. Use working-capital divergence and growth residuals in separate categories only when applicable. Show prior-year changes and repeated weakness where supported.
4. Keep signed IF as an experimental disagreement view. Defer LOF, SVM and PCA as primary decision tools. No evidence supports promoting a single multivariate score above the statistical screen.
5. Explain raw values, reference range, sign, applicable industry fallback and evidence quality. Statistical training ranges are descriptive, not confidence limits. Regression residuals combine model error and economics. Median replacement can break accounting identities. PCA contributions reflect transformed scale and component choice. None demonstrates cause.

## H. Phase 0C.3 requirements

The file results/phase_0c3_candidate_cases.csv contains 18 distinct issuers, including two agreement selections, three ML-specific, two statistical, three cash residual, three persistent weak cash, three quality review and two lower comparisons. Selection labels are relative to specified lists. Candidates can have additional characteristics. Lower rank does not establish normality. Some issuers overlap earlier investigations. No new issuer review occurred.

Before application development, independently verify statements and comparative editions, profit subtotal and discontinued items, zero placeholders, sales and prior bases, current asset and liability boundaries, inventory applicability, trade-receivable maturity and factoring, capex signs, financing-cost scope and equity definitions. Confirm narrower peers and reviewer budget. Collect independent decisions on both high and lower ranks with fresh reporting periods. Check alert yield by financial category and investigate whether disagreements add value after source correction. Debt, leases, EBIT and interest still need supplementary evidence. No credit or misconduct labels were inferred.

## I. Reproducibility

Use the PowerShell commands in README.md. The final local full pipeline took 189.20 seconds including 73.88 seconds for the main experiment process. logs/timings.txt contains all stages. The Python environment and pinned analysis packages are recorded in requirements.txt. The model screen used 31 F1 validation entries, targeted extensions and control repetitions. Counting all F0–F6 entries before matched controls, omission and screened repeats gives 61 including baseline replications, random, parameter and redundancy sensitivities. Optional covariance and random forest regression were omitted to limit scope.

The final run passed 18 tests. During development a consistency test caught differing row order in independent persistence analyses. Both now sort on observation ID before seeded draws. Grouped LOF and SVM settings are selected independently of chronological validation. See results/test_results.txt, results/output_hashes.csv, prior_sources.csv and manifest.csv. The final manifest covers deliverables except itself and runtime caches. Prior inputs were checked after execution. All work remained under phase_0c2.

