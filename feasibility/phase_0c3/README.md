# Phase 0C.3 • Offline financial validation

Read [the decision](PHASE_0C3_REPORT.md), [the checkpoint](CHECKPOINT.md) and [the case register](results/real_case_investigations.csv). No application code is included.

## Inputs and restoration

Use Python 3.13.7 from the existing root environment. requirements.txt lists the imported external packages. Keep the earlier feasibility tree in place. See ../../RESTORE.md. prior_sources.csv records earlier inputs relative to the repository root. This includes the original 0A.1 field ledger, 0B B5 variants, 0C.1 masks, 0C.2 model outputs, reports and source company metadata. Preserve all archived files including ignored large CSVs and logs needed by historical manifests.

New PDFs belong under evidence. Reused PDFs stay under ../phase_0b/evidence. Follow results/evidence_manifest.csv paths relative to feasibility, original links and SHA-256 values. Do not replace a historical filing with a later release. The six web-only filings have no local binary digest. Their archived material is a table transcription and locator, not a PDF. For exact replay use the existing transcription and verify the original page before relying on it. Unknown publication dates and legacy download dates remain unknown. Titles in the index are descriptive.

## Reproduce

From D:\ForensIQ with the original local inputs, run

~~~powershell
.\.venv\Scripts\python.exe -B feasibility/phase_0c3/tests/test_phase.py
~~~

This checks the current tables and binary evidence without fitting models. To rebuild only the generated 0C.3 outputs, preserve this delivery first and run

~~~powershell
.\.venv\Scripts\python.exe -B feasibility/phase_0c3/scripts/run.py
~~~

The runner checks historical hashes, processes saved financial transcriptions, creates a separate corrected research version, replays the judgments, writes derived tables and figures, runs tests and refreshes the manifest. It does not fetch evidence, rewrite earlier phases, train ML or reproduce the human interpretation process. The specification documents and decisions are manually authored. Timing text may differ between executions.

To check delivered hashes before any rebuild

~~~powershell
Set-Location D:\ForensIQ\feasibility\phase_0c3
Import-Csv manifest.csv | ForEach-Object {
  if ((Get-FileHash -Algorithm SHA256 -LiteralPath $_.file).Hash -ne $_.sha256) { throw $_.file }
}
~~~

## Source workflow

Acquisition used scripts/fetch.py with first, second and third as separate arguments for distinct URLs. These are recorded historical download jobs, not routine rebuild commands. They write status logs in evidence. Do not repeat inaccessible URLs. HTTPS verification stayed enabled. Supplementary web reading used full exchange documents, never snippets as numerical proof. Source acquisition logs distinguish attempted downloads from successfully viewed filings. Failed attempts can coexist with successful web access. The page inspection helper accepts a PDF stem and comma-separated one-based pages, for example E2E_2025:106,107,109. Scanned tables also received visual inspection.

- evidence/readings.txt contains printed values, PDF page numbers and units. evidence/editions.csv preserves selected original-year checks on comparative balances. evidence/notes.md explains interpretation. evidence/judgments.psv records manual assessments before joining scores.
- results/source_verification.csv contains one row per reviewed observation and slot, including unmatched slots. results/financial_cell_comparisons.csv preserves all transcribed editions. Use count_once for distinct standalone issuer, year and field totals. Prefer the original year in this count, but inspect every disagreement before approving comparisons. Results use the PAT-corrected core and 0C.1 inputs. original_crore keeps the earlier raw value. A blank comparison means unavailable, never zero.
- In results/working_capital_validation.csv the source gap is computed from one document, before the final feature-level exposure and quality filters. Percentage-point differences equal 100 times stored ratios. datasets/feature_eligibility.csv records per-feature masks, including analytical support for exploratory columns. It is not a blanket financial clearance.
- datasets/extended_C3_TR_v1.csv deliberately overrides only the verified current receivables errors and their dependent features. Other missing balances remain missing. The original full panel and archived models remain immutable. The provisional F5 score is a sensitivity calculation only.
- results/investigation_category_comparison.csv uses the outcome codes in the report. All cases have an issuer-specific rationale and follow-up. The six structured explanation records retain archived 0C.2 scores and use data from separate evidence tables.
- manifest.csv includes local evidence binaries, excludes itself and runtime caches and logs. Research source PDFs are deliberately excluded from Git. A Git checkout alone is insufficient for full replay.
