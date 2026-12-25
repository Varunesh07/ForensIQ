# ForensIQ India — agent handoff

## Current state

ForensIQ is an offline educational financial anomaly investigation prototype, implemented in `D:\ForensIQ`. Work on the existing `phase-1` branch. All analytical engine phases — **Phase 1A** (data foundation and DuckDB profiling), **Phase 1B** (reusable financial features), **Phase 1C.1** (statistical scoring and historical context), **Phase 1C.2** (approved ML diagnostics: signed Isolation Forest and RidgePlus cash regression), and **Phase 1D** (structured financial explainability, evidence integration, and unified pipeline orchestration) — are complete.

Use `git log -1 --oneline` and `git status -sb` to verify the current commit hash and working tree status. The Phase 1D completion commit is titled `Implement financial explainability and integrated analytical pipeline`. **Phase 2** (backend/API and investigation UI) has not started.

Read these files first:

- `AGENTS.md`, `README.md`, `RESTORE.md`
- `analytics/CHECKPOINT.md`, `analytics/README.md`
- `feasibility/phase_0c3/FINAL_PROJECT_SCOPE.md`, `FINAL_FEATURE_DICTIONARY.md`, `FINAL_MODEL_SPECIFICATION.md`
- `analytics/pipeline.py` and `analytics/explanations/pipeline.py` for the unified orchestration and Phase 1D contracts.

## Verified Phase 1D baseline

- Unified orchestrator: `analytics/pipeline.py` runs stages `1a -> 1b -> 1c1 -> 1c2 -> 1d` in dependency order, supports `--stages`, and supports `--validate-only` without retraining.
- Explanation rule version: `phase_1d_explanations_v1` (consuming dataset `phase_1b_C3_TR_v1`, reference `phase_1b_core_standalone_FY2018_2022`, scoring `phase_1c1_frozen_reference_v1`, models `phase_1c2_frozen_reference_v1`).
- Preserved populations: 1,082 extended (335 companies), 1,029 core-eligible (325 companies), 412 frozen FY2018–22 reference-only, 617 scored candidates (126 FY2023 validation, 491 FY2024–26 historical test), 53 quality-withheld. Zero anomaly ranks assigned to reference-only or quality-withheld rows.
- Primary queue preserved byte-exact: 617 rows, exact ID order, `Tail` score, `rank`, `tie_start_rank`, and `tie_count` matching Phases 1C.1 and 1C.2 (186 unique scores, 561 tied rows, max tie count 36).
- Peer support: 353 industry-supported observations, 264 pooled-fallback observations explicitly labeled as non-industry.
- ML diagnostics: 617 Isolation Forest scores (20 top-20 novelty alerts, non-causal median-replacement sensitivity); 601 supported RidgePlus conditional cash predictions; 16 out-of-support extrapolations withheld (NULL operational expected yield, residual, and weak-cash rank) with median comparator kept separate.
- Working-capital gates preserved: 9 receivables, 12 inventory, 6 both, 5 both & core. Astra Microwave `C3_TR_v1` receivables overrides remain held outside receivables-gap alerts.
- Generated outputs in `.local-data/analytics/phase_1d/`:
  - `observation_summary.parquet` (1,082 × 45, pk `id`)
  - `enriched_primary_queue.parquet` (617 × 58, pk `id`)
  - `observation_explanations.parquet` (11,592 × 33, pk `explanation_id`)
  - `financial_alerts.parquet` (2,934 × 29, pk `explanation_id`, across all 8 approved Phase 0C.3 categories)
  - `investigation_questions.parquet` (5,123 × 14, pk `question_id`, `is_verified_finding=False`)
  - `observation_evidence_links.parquet` (15,862 × 37, pk `evidence_link_id`, original vs. corrected vs. selected INR crore values)
  - `quality_review_explanations.parquet` (53 × 30, pk `id`, `anomaly_rank=NULL`)
  - `historical_case_investigations.parquet` (27 × 26, pk `case_id`: 18 Phase 0C.3, 7 Phase 0A.1, 2 Astra `C3_TR_v1` correction-ledger records; 22 in application panel, 5 outside)
  - `validation_summary.json` and `output_manifest.json` (SHA-256 digests, column schemas, primary keys, Phase 2 query keys)
- Integrity checks: 25 upstream fingerprints verified, 0 orphaned IDs, 0 orphaned question links, 0 missing observation explanations, 0 missing alert evidence refs, standalone basis everywhere.
- Test suite: **60/60 passed** (47 earlier Phase 1A–1C.2 regressions + 13 new Phase 1D tests including byte-for-byte deterministic replay of all 8 Parquet tables and both JSON manifests).

## Local inputs, outputs and commands

All private inputs and generated artifacts live in the Git-ignored `.local-data/` root. Keep them local and never overwrite redacted public extracts.

```powershell
git status -sb
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B -m analytics.pipeline --validate-only
# Run Phase 1D independently:
.\.venv\Scripts\python.exe -B -m analytics.explanations.pipeline
# Or rebuild all stages in dependency order:
.\.venv\Scripts\python.exe -B -m analytics.pipeline --stages all
```

Note: Parquet I/O uses DuckDB (`duckdb==2.0.1`); `pyarrow`/`fastparquet` are not installed or required.

## Next phase — Phase 2 (when explicitly requested)

Build the backend API and/or investigation UI directly on top of `.local-data/analytics/phase_1d/` (and upstream `phase_1b`/`phase_1c1`/`phase_1c2` tables only where full raw ratios or archived research tables are needed, e.g. `extended_financial_features.parquet` and `historical_*`).

- Join all tables on stable observation `id` (and verify `basis="standalone"` and `fy_end_year`).
- Keep primary tail queue order (`enriched_primary_queue.parquet`) separate from experimental Isolation Forest ranks, RidgePlus conditional residuals, and the 53-row `quality_review_explanations.parquet` queue.
- Expose `tie_count`, `tie_start_rank`, `tie_group_id`, and `tie_policy_note` for tied primary scores.
- Render pooled fallback rows explicitly as pooled (not industry comparisons), keep the 16 unsupported RidgePlus predictions withheld, preserve Astra `C3_TR_v1` holds, and keep `investigation_questions` (`is_verified_finding=False`) separate from `historical_case_investigations` (`automatic_new_investigation=False`) and any future user investigation notes.
- Do not repeat feasibility research, retrain models, introduce composite risk scores, or claim fraud/default/causal findings.
