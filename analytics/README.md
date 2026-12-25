# ForensIQ India analytics

Phase 1A provides an offline DuckDB data foundation for the historical standalone prototype. The original normalized files cover both reporting bases. The earlier feasibility experiments and their inputs remain immutable.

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
