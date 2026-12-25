# ForensIQ India — agent handoff

## Current state

ForensIQ is an offline educational financial anomaly investigation prototype, implemented in `D:/ForensIQ`. Work in the existing `phase-1` branch. Phase 1A data foundation, Phase 1B financial features, Phase 1C.1 statistical scoring and Phase 1C.2 machine learning integration are complete. The previous session stopped at the final staging step of Phase 1C.2; all implementation and validation work had finished. The completion commit is titled `Integrate multivariate anomaly detection and cash flow regression`. Use `git log -1 --oneline` and `git status -sb` to verify the current hash and status. Phase 1D is the next phase and has not started.

Read these files first:

- `AGENTS.md`, `README.md`, `RESTORE.md`
- `analytics/CHECKPOINT.md`, `analytics/README.md`
- `feasibility/phase_0c3/FINAL_PROJECT_SCOPE.md`, `FINAL_FEATURE_DICTIONARY.md`, `FINAL_MODEL_SPECIFICATION.md`
- `analytics/models/pipeline.py`, `analytics/statistics/pipeline.py` and `analytics/features/pipeline.py` for the existing integration contracts.

## Verified Phase 1C.2

- Frozen FY2018–22 reference: 412 observations. Isolation Forest (128 trees, up to 128 samples, seed 19027) and RidgePlus (alpha 5 with four approved cash-independent predictors) use training-only preprocessing. Median cash is the baseline.
- The 617 later-year core candidates retain the primary empirical-tail ranking, tie counts and order. Isolation Forest scores all 617. RidgePlus has 601 supported conditional predictions and 16 out-of-support diagnostic extrapolations withheld from operational residual ranking. The integrated table has 1,082 observations and 202 columns, including 412 reference-only rows and 53 quality-withheld rows. Working-capital gates remain 9/12/6/5.
- Original F1 time and company-grouped replay matched all 11,991 comparisons exactly. The full application test suite passed 47/47 (11 new ML tests, 36 earlier tests). Both models reload with identical predictions and diagnostics; all 30 generated files reproduced byte for byte. No known code bugs or pending Phase 1C.2 validation remain.

## Local inputs, outputs and commands

All private inputs and generated artifacts are in the Git-ignored `.local-data/` root. Keep them local. Public tracked extracts intentionally omit restricted issuer-industry mappings; do not restore private copies over them. The input hash manifest identifies the preserved original versions. Use only trusted locally generated model artifacts.

From the repository root in PowerShell:

```powershell
git status -sb
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
# Only when regeneration is required:
.\.venv\Scripts\python.exe -B -m analytics.features.pipeline
.\.venv\Scripts\python.exe -B -m analytics.statistics.pipeline
.\.venv\Scripts\python.exe -B -m analytics.models.pipeline
```

Use `.local-data/analytics/phase_1c2/integrated_analytical_dataset.parquet` and `integrated_primary_queue.parquet` as the integrated source. Supporting local files include `isolation_forest_scores.parquet`, `isolation_forest_diagnostics.parquet`, `ridge_cash_predictions.parquet`, `working_capital_context.parquet`, `output_schema.json`, `validation_summary.json`, `historical_model_validation.csv` and `models/`. Use Phase 1C.1 `feature_statistical_contributions.parquet` and `industry_comparisons.parquet`, and Phase 1B `feature_provenance.parquet`, to trace the evidence. Join using stable observation `id` and verify reporting basis and fiscal year. See `analytics/README.md` for the complete schemas and versions.

## Next phase — Phase 1D, when explicitly requested

Build the financial explanation and evidence integration layer using the validated datasets, authoritative prototype scope and financial feature/model contracts. Start by reading the requested Phase 1D specification. Preserve the empirical-tail ranking exactly; show Isolation Forest novelty, conditional cash residuals, peer context, trend measures and source-quality flags separately. Preserve the evidence-gated working-capital masks and avoid interpreting median-replacement effects as causal. Keep source references, corrected versus original values, reporting basis, fiscal period, model version and limitations visible. No new models, model selection or unsupported fraud/credit-risk claims are needed.

Add focused tests for the requested Phase 1D features, retain the existing regression suite, validate joins and eligibility, update the checkpoint and use a single plain descriptive commit after tests pass. Do not modify historical research results, create an alternative dataset, push, merge or expand into later phases without the owner's instructions.
