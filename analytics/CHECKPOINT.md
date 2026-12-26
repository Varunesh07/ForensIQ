# Phase 1A checkpoint

Status — Data foundation and SQL profiling implemented and validated on branch `phase-1`. The approved Phase 0C.3 commit `6ba3bbe450ac3757101683c59315b6eb5182b09c` was fast-forwarded into `main` before branching.

## Deliverables

- `analytics/config.py`, `data_catalog.py` and `profiling.py` provide root resolution, immutable input loading, schema validation, views and export.
- `analytics/queries/` holds reusable SQL, `analytics/requirements.txt` pins DuckDB, and `analytics/outputs/` holds the lightweight reproducible catalog and profiling artifacts.
- `tests/test_data_foundation.py` and `tests/test_profiling.py` cover local data and synthetic edge cases.
- Five historical receivables cases reproduced from source evidence (Bharat Forge, Caplin Point, Ashok Leyland, Dr. Reddy's and Coforge). Four were confirmed extraction errors. Caplin Point was classified as financially valid but unusual.

## Phase 1B input contracts

| Path relative to repository root | Required keys and purpose |
|---|---|
| data/raw/Phddata/downloads/fin_core_wide.csv.gz | symbol, basis, fy, fy_end_year, period_type, pages; as-extracted financial rows |
| feasibility/phase_0a1/field_quality.csv.gz | symbol, basis, fy, fy_end_year, field; raw, value, missing, future, eligible, unit, verified, corrected, suspected, higher |
| feasibility/phase_0b/matrix.csv and B5_PAT_v1.csv | id, symbol, basis, fy_end_year; original and PAT-corrected amounts, prior assets and sales |
| feasibility/phase_0c2/datasets/F0.csv and F1.csv | id, symbol, basis, fy_end_year; archived core feature observations and PAT sensitivity |
| feasibility/phase_0c3/datasets/extended_C3_TR_v1.csv | id, symbol, basis, fy_end_year; 26 ratios and TR_override |
| feasibility/phase_0c3/datasets/feature_eligibility.csv | id and 26 boolean masks |
| feasibility/phase_0a1/corrections_all.csv, feasibility/phase_0c3/results/correction_ledger.csv | symbol, basis, year, field, amounts and source provenance |

All amounts must be traceable to a version and input key. Use `analytics.profiling.open_database()` to inspect the provisional `core_population` (1,029 observations, 325 issuers). Start Phase 1B from the PAT_v1 matrix and 0A.1 field-quality inputs, using the final feature dictionary and eligibility flags to build and test the five core feature calculations. Check parity against F1 for eligible rows, preserving nulls and denominator and period rules. Keep versioned correction ledgers, unresolved fields and the C3 Astra working-capital hold visible.

## Reproduction and tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r analytics/requirements.txt
.\.venv\Scripts\python.exe -m analytics.profiling
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B D:\ForensIQ_Publication_Backup\workspace\feasibility\phase_0c3\tests\test_phase.py
git log -1 --oneline
git status -sb
```

All 10 new tests passed, covering the catalog, actual population and correction counts, verified versus unresolved zero, duplicate handling, reporting basis separation, missing periods, denominator handling and reproduction of the five archived cases. All 14 saved Phase 0C.3 regression tests also passed.

The Phase 1A implementation commit uses the message `Implement financial data foundation and DuckDB profiling`. The active branch is phase-1. The origin is the approved GitHub repository, and the upstream dataset checkout remains unchanged. Retrieve the current consolidation commit using the Git command above.

Remaining development begins with Phase 1B financial feature engineering. Subsequent scoring, explanations, backend, frontend and deployment remain deferred. Earlier unresolved evidence and scope limitations carry forward.

The original private commit hashes above identify the preserved research history. The sanitized public history has different hashes. Public issuer-level industry fields are blank; use the exact authorized data root documented in RESTORE.md for full reproduction.

After consolidation, D:/ForensIQ is the active workspace. The analytics runner automatically uses `.local-data/` with the exact full catalog inputs, including the original industry labels, corrected values and eligibility information. Local profiling outputs are written under that ignored root. The verified backup preserves the original research tree for historical regression checks. Phase 1B may begin from the private PAT_v1 matrix and eligibility masks after the consolidation verification.

Consolidation verification passed all 10 Phase 1A tests and all 14 saved Phase 0C.3 regression tests. All 10 regenerated profiling CSVs matched the saved records exactly, including 1,029 core observations across 325 issuers, 19 industry labels and the five receivables investigations.

## Phase 1B checkpoint

Implemented the reusable calculation, input selection, versioned correction, eligibility, registry, validation and export modules under `analytics/features/`. The complete private inputs resolve through the existing Phase 1A configuration. Nine previously archived supplemental files were mirrored into `.local-data/` with verified SHA-256 values.

Run from the project root with the existing virtual environment:

```powershell
.\.venv\Scripts\python.exe -B -m analytics.features.pipeline
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

Generated local datasets are in `.local-data/analytics/phase_1b/`. The replay produced 1,082 standalone FY2018–26 observations across 335 companies and 1,029 provisional core observations across 325 companies. The historical 9 receivables, 12 inventory, 6 joint and 5 joint-core gates matched. All 26 feature definitions, 7 deferred entries and 28,132 final eligibility decisions matched the approved contracts. No numerical, missing-value, metadata, source flag or classification discrepancies remained across 114 validation comparisons. The 10 inherited corrections, 2 PAT_v1 corrections and 2 C3 trade corrections retain provenance; the seven revised Astra feature cells remain outside the approved trade-receivable screen.

All 26 application tests passed (16 new Phase 1B tests and 10 Phase 1A tests), as did all 14 saved Phase 0C.3 regressions. A second pipeline execution reproduced all 12 generated files byte for byte.

The Phase 1B commit is `Implement reusable financial feature engineering pipeline` on phase-1. Phase 1C starts from `core_financial_features.parquet`, `extended_financial_features.parquet`, `feature_eligibility.parquet` and `feature_provenance.parquet` in the private output directory, using the frozen model specification and stable observation IDs. No anomaly scoring or new model experiments have been performed.

## Phase 1C.1 checkpoint

The statistical scoring, historical context and archived replay modules are under `analytics/statistics/`. Run `.\.venv\Scripts\python.exe -B -m analytics.statistics.pipeline` from the active workspace. Outputs remain in `.local-data/analytics/phase_1c1/`. The exact supplemental archive files in `replay.py` were mirrored with verified SHA-256 fingerprints.

The Phase 1B population remains unchanged: 1,082 observations and 1,029 joint core-eligible rows. The frozen application reference uses 412 FY2018–22 rows, 126 FY2023 and 491 FY2024–26 observations are scored, and 53 quality-withheld rows remain separate. Working-capital eligibility is unchanged. Industry support covers 353 scored observations across all five features; the remaining 264 use pooled fallback. Historical eligible adjacent periods cover 559 rows, and three-to-five-year prior cash context covers 163 rows.

The original F1 benchmark replay matched 3,633 scores and 3,633 original ordinal ranks, 18,165 feature deviations and 7,090 historical indicator values. The largest score difference was approximately 1.78e-15 at 1e-9 absolute and relative tolerance. This comparison uses the archived population and operations, separate from application scores. No model selection, synthetic experiments, Ridge or Isolation Forest were performed.

All 36 application tests passed, including 10 Phase 1C.1 tests and the 26 Phase 1A/1B regressions. Deterministic generation reproduced all 13 output files byte for byte. The archived reference-detail comparison also matched 18,165 feature records (observed value, reference center, scale and reference percentiles).

Phase 1C.2 should use the existing Phase 1B Parquet inputs, frozen statistical `reference_population.parquet`, `statistical_scores.parquet`, `ranked_investigation_candidates.parquet` and `feature_statistical_contributions.parquet`. Join on observation ID and keep model scores and quality reviews separate. The complete command and output contract are in analytics/README.md.

## Phase 1C.2 checkpoint

Approved signed Isolation Forest, RidgePlus cash and the training median comparator are implemented in `analytics/models/`. Execute `.\.venv\Scripts\python.exe -B -m analytics.models.pipeline` from the active workspace. The archived dependencies listed in `replay.py` are mirrored and fingerprinted under the private input root. All generated results and local Joblib artifacts remain in `.local-data/analytics/phase_1c2/`.

The frozen 412 FY2018–22 references and original 617 scored candidates are unchanged. Isolation Forest scores all 617; RidgePlus has all 617 eligible input rows, with 601 supported conditional predictions and 16 outside the training predictor envelope withheld from operational residuals. Median cash covers all 617. The integrated dataset has 1,082 rows and 202 columns, and its 617-row primary queue preserves all original statistical ranks, tie groups and order. The top-20 statistical and forest queues overlap in 11 observations, with 9 unique to each. Working-capital gates remain 9 receivables, 12 inventory, 6 joint and 5 joint-core; no Huber working-capital estimator is refitted.

Chronological and company-grouped historical F1 replay matched all 11,991 compared values exactly, including model scores, ranks, real cash prediction metrics, actual/predicted/residual values and median-replacement diagnostics. Both saved application models reload with identical predictions and diagnostics. Application conditional cash evaluation on the common in-support cohort yielded FY2023 (124 rows) RidgePlus MAE 0.05138, RMSE 0.06902, R² 0.25308 versus median 0.05858, 0.07988, -0.00048. FY2024–26 (477 rows) RidgePlus yielded 0.05194, 0.07480, 0.21554 versus median 0.05909, 0.08445, -0.00006. These are retrospective conditional prediction results. Historical synthetic and deferred-model evaluation rows are archived separately with metric and scenario provenance.

Phase 1D starts with `integrated_analytical_dataset.parquet`, `integrated_primary_queue.parquet`, `isolation_forest_scores.parquet`, `isolation_forest_diagnostics.parquet`, `ridge_cash_predictions.parquet`, `working_capital_context.parquet`, the existing statistical feature contributions and Phase 1B provenance. Keep the primary tail rank fixed and model-specific diagnostics separate. Detailed financial explanation and narrative generation remain deferred.

All 47 application tests passed, including 11 new Phase 1C.2 tests and all 36 Phase 1A–1C.1 regressions. A final deterministic replay reproduced all 30 generated files byte for byte, including both model artifacts. Input fingerprints were rechecked after generation.

### Interrupted session review and handoff

The prior session stopped after validation and staging, immediately before committing. On resumption the base was `f67712274be2b9f551add8c84187cf4698ace18f` on `phase-1`. The complete Phase 1C.2 implementation, documentation and 11 tests were already staged. All 11 focused tests passed again, and 25 input fingerprints and both model checksums were reverified. No partial modules, outstanding acceptance criteria or known failing operations remained. The implementation commit is titled `Integrate multivariate anomaly detection and cash flow regression`; use `git log -1 --oneline` to retrieve its actual ID. All historical results and private input versions are preserved.

Phase 1A, 1B, 1C.1 and 1C.2 are complete (Phase 1C.2 committed as `42ea6db` on `phase-1`).

## Phase 1D checkpoint

Structured financial explainability, source evidence integration, separate quality-review explanations, authoritative historical case integration, and the unified pipeline orchestrator (`analytics/pipeline.py`) are implemented under `analytics/explanations/` and `analytics/pipeline.py`.

Execute independently or through the unified runner from `D:\ForensIQ`:

```powershell
.\.venv\Scripts\python.exe -B -m analytics.explanations.pipeline
.\.venv\Scripts\python.exe -B -m analytics.pipeline --stages 1d
.\.venv\Scripts\python.exe -B -m analytics.pipeline --validate-only
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

Generated private outputs reside in `.local-data/analytics/phase_1d/` (8 Parquet tables + `validation_summary.json` + `output_manifest.json`, written via DuckDB): `observation_summary` (1,082 rows, 45 cols), `enriched_primary_queue` (617 rows, 58 cols), `observation_explanations` (11,592 rows, 33 cols), `financial_alerts` (2,934 rows, 29 cols), `investigation_questions` (5,123 rows, 14 cols), `observation_evidence_links` (15,862 rows, 37 cols), `quality_review_explanations` (53 rows, 30 cols), and `historical_case_investigations` (27 rows, 26 cols: 18 Phase 0C.3, 7 Phase 0A.1, 2 Astra `C3_TR_v1` correction-ledger records).

All 25 upstream Phase 1C.2 input fingerprints verified before generation. All baseline populations matched exactly (1,082 extended / 335 firms, 1,029 core / 325 firms, 412 frozen FY2018–22 reference-only, 617 scored [126 FY2023 + 491 FY2024–26], 53 quality-withheld, 353 industry-supported, 264 pooled fallback, 617 IF, 601 RidgePlus supported, 16 RidgePlus out-of-support withheld, WC gates 9/12/6/5). Exact primary tail score, rank, tie group, and observation-ID ordering matched Phases 1C.1 and 1C.2. Zero anomaly ranks appear on reference-only or quality-withheld observations, zero out-of-support RidgePlus extrapolations leak into operational columns, Astra receivables-gap holds remain enforced, and all integrity checks reported zero orphans or missing references.

All 60 application tests passed (47 existing Phase 1A–1C.2 regressions + 13 new Phase 1D tests), including byte-for-byte deterministic replay of all 8 Parquet tables and both JSON manifests. Full rebuild of Phases 1A–1C.2 was not rerun in this phase because upstream artifacts and all 25 input fingerprints matched unchanged; `--validate-only` and independent Phase 1D execution both passed.

The Phase 1D commit is titled `Implement financial explainability and integrated analytical pipeline` on `phase-1`. Phase 1A–1D analytical engine implementation is complete. Next requested phase is Phase 2 (backend/API and UI); stop here without starting Phase 2. See root `HANDOFF.md` for Phase 2 handoff guidance.
