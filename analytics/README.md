# ForensIQ India analytics

The `analytics/` package implements the complete offline analytical engine across Phases 1A–1D for the historical standalone prototype: DuckDB data foundation (`profiling.py`), reusable financial features (`features/`), frozen-reference statistical scoring and historical indicators (`statistics/`), approved ML diagnostics (`models/`), structured financial explainability and evidence integration (`explanations/`), and unified orchestration (`pipeline.py`). Earlier feasibility experiments and their inputs remain immutable.

## Reproduce locally

From the repository root, with the existing archived research inputs restored as described in [RESTORE.md](../RESTORE.md):

```powershell
.\.venv\Scripts\python.exe -m pip install -r analytics/requirements.txt
.\.venv\Scripts\python.exe -m analytics.profiling
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The runner creates an in-memory DuckDB database for each execution. No persistent database is needed. In the active D:/ForensIQ workspace it automatically uses the complete ignored `.local-data/` root and exports regenerated CSVs to `.local-data/analytics/outputs/`. The tracked [outputs](outputs/) document the established publication results. Supply `--root` or the `FORENSIQ_ROOT` environment variable to resolve inputs elsewhere and `--output` to use a different results directory. Without a local input mirror or explicit setting, the default root derives from the package location.

Use `open_database()` and `run_query(db, name)` from `analytics.profiling` for interactive SQL.

```python
from analytics.profiling import open_database, run_query

with open_database() as db:
    print(db.sql("SELECT count(*) FROM core_population").fetchall())
    print(run_query(db, "reproduced_cases").fetchall())
```

## Data foundation

[data_catalog.csv](outputs/data_catalog.csv) records observed dimensions, relative paths, versions, lineage, basis, usage and limitations. The schema contracts and loader live in [data_catalog.py](data_catalog.py).

- Original issuer JSONs and upstream normalized core-wide and tidy tables remain in `data/raw/Phddata`. Core-wide contains 28,060 financial statement records across 1,270 companies and 15,489 distinct company-years. Tidy contains 1,220,350 financial values. Separate bank, insurer and NBFC wide tables have sector-specific schemas and fall outside this core profile.
- The Phase 0A.1 field-quality table retains 392,840 field records, raw and revised values, nulls, unit and verification flags. A numeric zero without verification requires a source-label check. No missing amount is converted to zero.
- Phase 0B's original matrix and PAT_v1 are distinct 1,082-row versions. F0 preserves the original five-feature research and F1 uses the PAT sensitivity. The 0C.2 extended file and C3_TR_v1 carry 26 ratios and the latter keeps the two Astra overrides visible.
- The `core_population` view joins F1 to the Phase 0C.3 feature-eligibility table by observation ID. Its five joint gates produce 1,029 observations across 325 standalone issuers. The population is provisional and retains unverified but otherwise eligible observations.
- Existing ledgers and evidence metadata support three correction versions. Original amounts, corrected values, and reasons are exposed together in the comparison query. Historical evidence remains targeted and some filing references are available only as archived metadata.

## Profiling

| SQL output | Content |
|---|---|
| dataset_summary, year_coverage | Statement records, distinct issuers and company-years, reporting basis and fiscal coverage |
| field_coverage | Missing, verified and unverified zero counts, unresolved and quarantined amounts, availability and eligibility |
| duplicate_records | Multiple reporting periods or source keys within a company, basis and fiscal year |
| growth_outliers | General SQL LAG investigation query, across revenue, assets, receivables and inventory |
| financial_distributions | Descriptive statistics, quartiles and 1st/99th percentiles across eligible amounts and archived ratios |
| industry_coverage | F1 and gated core counts by industry and year, with fewer than ten issuers flagged as thin |
| correction_comparisons | 37 ledger or versioned correction rows with evidence links |
| reproduced_cases | Five prior receivables findings with original amounts, archived source amounts and rates, ledger overrides and evidence |

Growth uses the upstream as-extracted core-wide table, selects unique fiscal records by company and reporting basis, excludes ambiguous annual groups and requires consecutive years. Zero, missing or invalid denominators have no growth value. Small bases below 0.1% of the current closing assets are flagged independently. The queue uses absolute growth of 500% or more, small bases or zero denominators as illustrative investigation filters. The exported queue contains its first 200 ordered results. The full query and reproduced-case join operate on all candidates.

DuckDB operationalizes the earlier Pandas investigations. The general growth query contains no issuer names. Its result joins to archived source evidence on company, basis, year and matching original amounts. Corrected rates use the verified source figures for the relevant editions. A separate ledger-based rate is provided when a ledger entry exists. Coforge uses a restated comparative, and Caplin Point retains confirmed unusual growth with its original/source amounts and reporting limitations. No new financial source verification or ML fitting occurred.

The upstream normalized inputs can have uncertain units, non-current/current classification errors, gaps, reporting-scope changes and restated comparatives. Financial distributions of archived C3 ratios include research-only values. Use the eligibility mask for any later screening and preserve the Astra working-capital hold. An unusual value is an investigation candidate and requires financial context.

Public extracts withhold issuer-level industry assignments. For full original data and industry profiles, use the authorized private input root as described in [RESTORE.md](../RESTORE.md). Historical aggregate outputs remain available.

## Phase 1B financial feature pipeline

Run from the active workspace with the complete private input root.

```powershell
.\.venv\Scripts\python.exe -m pip install -r analytics/requirements.txt
.\.venv\Scripts\python.exe -B -m analytics.features.pipeline
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

The pipeline uses Phase 1A's data catalog and DuckDB, plus the exact supplemental archived paths in `analytics/features/inputs.py` (`FEATURE_INPUTS`). These are restored into `.local-data/` and fingerprinted in the local input manifest. The command supports `--root` and `--output`; by default it writes to `.local-data/analytics/phase_1b/`. Generated private files must stay ignored.

The five core calculations, in numerical fraction units, use INR crore inputs with S = operating revenue, P = total annual PAT, C = CFO and A = closing assets. Subscript 0 denotes the immediately preceding compatible fiscal year.

| Feature | Formula |
|---|---|
| sales_growth | (S − S0) / S0 |
| net_margin | P / S |
| asset_growth | (A − A0) / A0 |
| ocf_assets | C / A |
| accruals | (P − C) / ((A + A0) / 2) |

The registry implements 26 definitions from the final Phase 0C.3 dictionary (5 core, 5 specialized, 8 descriptive and 8 exploratory) and records 7 deferred definitions and their evidence requirements. Missing values remain null, negative earnings and cash flows are retained, denominators must be positive and relevant bases below 0.1% of closing assets are flagged. Fiscal joins require exact adjacent years and consistent basis. Earlier field and feature quality gates, edition/scope holds and the four-slot common-edition working-capital evidence gates are preserved. The two Astra C3 corrections are calculable in their seven approved affected feature cells and remain held for receivables eligibility. The 2 PAT_v1 overrides and 10 inherited 0A.1 ledger corrections retain source keys and edition information. Provisional admission does not imply independent source audit.

| Local output | Use |
|---|---|
| extended_financial_features.parquet | 1,082 observations, 26 calculated feature columns and metadata |
| core_financial_features.parquet | 1,029 jointly eligible observations with five approved features |
| feature_eligibility.parquet | Per-observation, per-feature calculability, role, gates and review reasons |
| feature_provenance.parquet | Original and selected amounts, source flags, corrections and evidence references |
| feature_registry.csv, feature_coverage.csv | Definition contract and available/eligible counts |
| correction_application.csv, correction_feature_changes.csv, working_capital_evidence.csv | Correction and specialized evidence replay |
| input_manifest.csv, discrepancy_report.csv, validation_summary.json | Input fingerprints and observation-level validation |

The frozen replay matched 5,410 comparable F1 core values, 23,885 PAT_v1 extended values and 23,887 C3_TR_v1 extended values, with zero numerical or missing-value mismatches at absolute and relative tolerance 1e-9. All 28,132 archived per-feature eligibility decisions matched exactly. The core cohort is 1,029 observations across 325 issuers; receivables and inventory gap gates admit 9 and 12 observations, respectively, with 6 jointly eligible and 5 jointly core-eligible. The pipeline also checks the earlier source-cell flags, common-edition evidence and correction sensitivity; a mismatch fails generation.

For Phase 1C consume the core Parquet file by stable observation ID, keep the extended and eligibility Parquet files for contextual and specialized modules, and join source input provenance when investigating exclusions. Use the approved final model specification for chronological reference sets. This phase performs no scoring, training, or independent financial source research.

## Phase 1C.1 statistical scoring

Run with the validated Phase 1B output directory and the original archived F1 benchmark inputs restored under the private root. The additional archived paths are listed in `analytics/statistics/replay.py` (`ARCHIVE`).

```powershell
.\.venv\Scripts\python.exe -B -m analytics.statistics.pipeline
```

The application freezes a pooled reference of 412 provisional core-eligible FY2018–22 observations (201 issuers). FY2023 is the validation partition and FY2024–26 is the historical-test partition. Both later partitions receive retrospective scores from the same frozen reference. The 412 reference rows are excluded from the ranked queue; the 53 quality-withheld observations enter only the separate review outputs. This is retrospective screening because actual filing-date availability has not been established. The original 1,082-observation F1 benchmark remains a separate population.

The primary score is the maximum positive oriented empirical deviation, `(L+U+1)/(n+1) - 1`, where L and U are strict-below and at-or-below counts. All five core features point toward the upper tail except operating cash yield, which points toward the lower tail. Tied candidate scores use stable observation IDs, with tie counts displayed. Review capacities are 5, 10, 20 and 50; `analytics.statistics.scoring.review_queue(scores, budget=20)` selects a capacity without changing the rank.

Supporting scores use sample-standard-deviation Z, positive oriented mean and maximum, modified Z with `1.4826 × MAD` and `IQR / 1.349` fallback, and distance beyond the nearest quartile divided by IQR. The MAD and IQR directional aggregate is the mean; maximum absolute Z, MAD and IQR and opposite-direction Z are separate contextual views. Zero or numerically degenerate scales (machine epsilon relative to reference magnitude) suppress the affected dispersion component in the application. Empirical tails remain defined on a sufficiently supported constant reference. No combined risk score is fitted.

Industry context requires at least 25 finite reference observations and 8 distinct reference issuers for each feature. Unsupported or degenerate industry spreads fall back to the pooled reference with explicit reasons and actual support. Historical indicators use consecutive eligible fiscal observations, reset at gaps and quality/scope breaks, and use three to five prior years for cash medians, strict lower-tail comparisons, median pairwise slopes and EWMA alpha 0.5. Repeated top-20 annual primary membership uses the approved default review budget within each scored year against the frozen reference. It is supporting context, separate from the combined later-year queue.

Private outputs under `.local-data/analytics/phase_1c1/`:

| File | Contents |
|---|---|
| `statistical_scores.parquet` | Observation-level primary and diagnostic scores, chronology and quality flags |
| `feature_statistical_contributions.parquet`, `empirical_tail_scores.parquet` | Signed inputs, directions, reference statistics, counts, tail contributions and source-quality context |
| `industry_comparisons.parquet` | Feature values, selected peer/pooled quartiles, percentiles, reference period and support |
| `historical_indicators.parquet` | Adjacent changes, repeated cash/accrual flags, rolling references, support and history status |
| `ranked_investigation_candidates.parquet` | Stable primary ranks with exact tie groups, configurable budgets and historical diagnostics |
| `reference_population.parquet` | Frozen reference IDs, five feature values and reference/version metadata |
| `withheld_observations.parquet`, `withheld_feature_reasons.parquet` | Separate quality queue, input restrictions and correction/evidence references |
| `historical_benchmark.csv`, `historical_indicator_benchmark.csv`, `input_manifest.csv`, `validation_summary.json` | Archived numerical comparisons, immutable input hashes and run outcomes |

The original F1 chronological replay matched all 3,633 real-observation scores and ordinal ranks over seven statistical methods, 18,165 signed feature deviations and 7,090 historical indicator values within absolute and relative tolerance 1e-9. Archived zero-scale conventions are used only for the benchmark replay. The new application has 617 scored later-year observations, 353 with fully supported industry comparisons and 264 using pooled fallback. Adjacent historical context is available for 559 eligible observations and three-to-five-year cash context for 163. New scores are investigation priorities; prior synthetic performance is not an application evaluation.

Phase 1C.2 should join its approved ML or regression outputs to these files by `id`, using `reference_population.parquet` and the existing feature versions. Keep statistical tail rank, contextual methods, future ML diagnostics and quality items distinct.

## Phase 1C.2 machine learning integration

Run with the validated Phase 1B and Phase 1C.1 private outputs and the exact archived research artifacts enumerated in `analytics/models/replay.py` (`ARCHIVE`). The pipeline verifies the Phase 1B fingerprints recorded by Phase 1C.1 before fitting either model.

```powershell
.\.venv\Scripts\python.exe -m pip install -r analytics/requirements.txt
.\.venv\Scripts\python.exe -B -m analytics.models.pipeline
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

The default private output is `.local-data/analytics/phase_1c2/`; `--root` and `--output` can select an alternate authorized local input and output directory. No external fitting service is used.

| Model | Approved configuration |
|---|---|
| Signed Isolation Forest | Ordered sales growth, net margin, asset growth, OCF/assets, accruals. Apply `asinh(x / d)` with training-only `d = 1.4826 MAD`, falling back to `IQR / 1.349` when scaled MAD is at most `1e-10`, then the archived unit-scale fallback for a zero IQR. No centering. Use 128 trees, at most 128 samples, all features, seed 19027 and negative `score_samples` for higher anomaly priority. |
| RidgePlus cash | Target is OCF/closing assets; ordered sales growth, asset growth, net margin, asset turnover. Transform predictors with `sign(x) log1p(abs(x)/0.1)`, center using training median and divide by training IQR, with the archived unit-scale fallback for zero IQR. Ridge alpha 5, fitted intercept, default deterministic solver. Residual is actual minus expected; weak-cash score is its negative. |
| Median cash | Training median of the identical RidgePlus target. Actual minus median is the residual; its negative is the weak-cash comparator. |

Both application models fit the exact frozen 412 FY2018–22 core-eligible references and exclude FY2023–26 from preprocessing and fitting. The 617 Phase 1C.1 candidates receive Isolation Forest scores and median comparison values. All 617 have eligible Ridge inputs, but 16 fall outside at least one training predictor's raw min/max envelope. Their raw extrapolations remain explicitly diagnostic; expected cash yield, operational residual and residual rank are withheld. The remaining 601 receive conditional cash estimates. No point-in-time future cash flow forecast or calibrated financial-risk probability is claimed.

The model-specific queues order higher Isolation Forest novelty and larger positive weak-cash residuals separately. Median-replacement diagnostics use the transformed training median, with impact equal to original anomaly score minus the replacement score from the fixed fitted forest. Such combinations may violate financial identities, so impact is investigative context only. The primary statistical ranking, tie groups and review capacities are preserved exactly. At review budget 20 the statistical and Isolation Forest views have 11 shared candidates and 9 unique to each. No automatic reranking or combined score is performed.

| Private output | Contents |
|---|---|
| `isolation_forest_scores`, `isolation_forest_diagnostics` | Raw and oriented scores, independent ranks, model/reference and median-replacement diagnostics |
| `ridge_cash_predictions` | Actual, supported Ridge expected yield, residual and weak-cash rank; raw diagnostic extrapolation, predictor support and median comparator |
| `model_rank_agreement`, `model_agreement_summary.csv` | Separate method membership at 5, 10, 20 and 50 |
| `integrated_analytical_dataset`, `integrated_primary_queue` | One row per stable observation ID; the 1,082-row integrated table includes all features, historical/industry context, original statistical scores/rank, ML context, quality status and model versions. The 617-row primary queue retains its original order. |
| `model_training_membership`, `working_capital_context` | Frozen training IDs and evidence-gated descriptive working-capital gaps (9 receivables, 12 inventory, 6 joint, 5 joint/core) |
| `historical_*` | Archived synthetic summary/trial records, split memberships, feature/dataset configurations, regression evaluation, real rankings, source case investigations and perturbations; separate historical model numerical validation CSV |
| `application_cash_evaluation.csv`, `research_evaluation_metadata.json`, `input_manifest.csv`, `validation_summary.json` | Conditional retrospective evaluation, archived scenario/metric definitions, input hashes and validation |
| `models/IF_signed.joblib`, `models/RidgePlus_cash.joblib` and matching JSONs, `model_metadata.json` | Fitted estimators and preprocessing, feature order, reference membership and training-input fingerprints, seed/parameters, versions and artifact SHA-256 |

Table names without a suffix are Parquet files. `output_schema.json` lists actual Parquet column names, types, row counts and application unique keys. Observation-level joins use `id`, with `symbol`, `fy_end_year` and `basis` consistency checked when available; median-replacement diagnostic rows use `id` and `feature` together. Training membership, statistical ranking and quality-withheld status remain distinct. Historical evaluations retain original population/configuration, partition, scenario and metric fields. Archived Huber, LOF, SVM and PCA rows are research context; these estimators are not trained in this pipeline.

Model reload is verified against locally produced artifacts and an independently known checksum with `load_trusted_model(..., trusted=True)`. A checksum checks bytes but does not establish trust; never load downloaded or untrusted Joblib files. The loader checks model type, feature order, preprocessing, estimator parameters and recorded dependency versions. The fresh application run verifies identical before/after reload predictions and diagnostics.

Archived real F1 chronological and company-grouped replay reproduced all 11,991 compared values, including signed forest scores/ranks, cash predictions/residuals/ranks, original regression metrics and median-replacement impacts, with zero mismatches and maximum absolute difference zero at relative and absolute tolerance 1e-9. This is historical reproduction, separate from the newly generated application conditional evaluation.

Application evaluation uses only the common in-support cohorts and compares both cash methods on the same rows. Values are cash-yield fractions.

| Partition | n | Model | MAE | RMSE | R² |
|---|---:|---|---:|---:|---:|
| FY2023 | 124 | RidgePlus | 0.05138 | 0.06902 | 0.25308 |
| FY2023 | 124 | Training median | 0.05858 | 0.07988 | -0.00048 |
| FY2024–26 | 477 | RidgePlus | 0.05194 | 0.07480 | 0.21554 |
| FY2024–26 | 477 | Training median | 0.05909 | 0.08445 | -0.00006 |

These conditional retrospective errors do not validate prospective forecasting. Historical synthetic AP/AUC and review-budget metrics are archived injection experiments and cannot estimate real misconduct or credit risk accuracy.

## Phase 1D financial explainability and unified pipeline

Run independently against validated Phase 1B, 1C.1, and 1C.2 private artifacts, or orchestrate all stages through the unified entry point `analytics/pipeline.py`:

```powershell
# Run Phase 1D independently:
.\.venv\Scripts\python.exe -B -m analytics.explanations.pipeline
# Validate existing outputs and SHA-256 manifests without rebuilding or retraining:
.\.venv\Scripts\python.exe -B -m analytics.pipeline --validate-only
# Rebuild specific stages in dependency order or the full engine:
.\.venv\Scripts\python.exe -B -m analytics.pipeline --stages 1d
.\.venv\Scripts\python.exe -B -m analytics.pipeline --stages all
```

`analytics/explanations/` separates rule constants/formatting (`rules.py`), statistical/peer/tie explanations (`statistical.py`), Isolation Forest and RidgePlus diagnostics (`model_context.py`), financial alerts/historical/working-capital explanations (`financial.py`), source evidence links and authoritative historical case integration (`evidence.py`), separate quality-review explanations (`quality.py`), deterministic human investigation questions (`investigation.py`), and DuckDB Parquet export + validation (`pipeline.py`). All Parquet I/O uses DuckDB.

Generated outputs reside in `.local-data/analytics/phase_1d/`:

| File | Rows | Key | Purpose |
|---|---:|---|---|
| `observation_summary.parquet` | 1,082 | `id` | Compact Phase 2 index across scored (617), reference-only (412), and quality-withheld (53) rows; `rank`, `Tail`, and `if_rank` are strictly NULL for non-scored rows |
| `enriched_primary_queue.parquet` | 617 | `id` | Primary empirical-tail queue preserving exact Phase 1C.1/1C.2 score, rank, tie group, and ID order with concise headline, peer/history status, IF/Ridge status, WC gates, and alert/evidence counts |
| `observation_explanations.parquet` | 11,592 | `explanation_id` | Structured component explanations (`statistical_feature`, `industry_context`, `historical_context`, `isolation_forest`, `isolation_forest_feature`, `ridge_cash`, `working_capital`, `reference_only`, `quality_review`) |
| `financial_alerts.parquet` | 2,934 | `explanation_id` | One-to-many alerts across the 8 approved Phase 0C.3 categories (`Earnings quality`, `Unusual growth`, `Weak cash generation`, `Working capital`, `Liquidity`, `Historical deterioration`, `Multivariate unusualness`, `Data quality`) |
| `investigation_questions.parquet` | 5,123 | `question_id` | Deterministic suggested human-review questions linked to alerts (`is_verified_finding=False`) |
| `observation_evidence_links.parquet` | 15,862 | `evidence_link_id` | Deduplicated `(id, field, input_year)` provenance linking original extracted, corrected, and selected INR crore values, units, editions, and existing manifest URLs/pages |
| `quality_review_explanations.parquet` | 53 | `id` | Separate data-quality review explanations for withheld rows using exact Phase 1B restriction tokens, with `anomaly_rank=NULL` |
| `historical_case_investigations.parquet` | 27 | `case_id` | Authoritative research cases (18 Phase 0C.3, 7 Phase 0A.1, 2 Astra `C3_TR_v1` correction-ledger records) with `in_application_panel` and `automatic_new_investigation=False` |
| `validation_summary.json` | — | — | Baseline counts, primary-queue preservation checks, coverage breakdowns, and integrity checks |
| `output_manifest.json` | — | — | Exact Parquet column names/types, row counts, primary keys, SHA-256 digests, versions, and Phase 2 query keys |

Key rules and limitations:

- Statistical tail rarity is separated from adverse performance and never described as fraud or default probability.
- Primary alert headlines distinguish primary tail drivers (`tail_directional == Tail`) from above-/below-median contributing signals without introducing new numerical cutoffs.
- Pooled fallback rows (264) explicitly state that industry support (<25 obs or <8 distinct companies) was unavailable and must not be displayed as industry comparisons.
- Isolation Forest median-replacement shifts are framed strictly as non-causal sensitivity diagnostics that may break financial identities.
- RidgePlus out-of-support observations (16) keep operational expected cash yield, residual, and weak-cash rank as NULL; the frozen training median comparator stays separate.
- Working-capital alerts enforce strict common-edition eligibility (`9/12/6/5`); Astra Microwave `C3_TR_v1` receivables overrides remain held outside receivables-gap alerts.
- Suggested investigation questions remain distinct from historical verified findings. No editable notes, backend APIs, or frontend UI exist in Phase 1.
