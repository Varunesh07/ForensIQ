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
