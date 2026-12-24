# ForensIQ India • Phase 0C.2

Start with PHASE_0C2_REPORT.md and CHECKPOINT.md. This is an offline research benchmark. All issuer rankings await independent review.

## Reproduce

Use PowerShell in D:\ForensIQ with the existing environment. No downloads or installs are required. Read-only checks of the delivered files can be run with

~~~powershell
Set-Location D:\ForensIQ\feasibility\phase_0c2
..\..\.venv\Scripts\python.exe -B tests/test_research.py
~~~

To regenerate the tables, figures, evaluation logs and tests, preserve the current delivery first. From the same directory run

~~~powershell
..\..\.venv\Scripts\python.exe -B scripts/run.py
~~~

The runner writes within phase_0c2 and refreshes the manifest. The report, checkpoint and summary are frozen interpretations of the delivered run. Review them manually after any input or code change. Runtime columns, gzip headers, environment caches and logs need not be byte-identical. Do not use optimized Python because some integrity checks use assertions.

## Data map

- prior_sources.csv contains input SHA-256 values relative to feasibility. datasets retains separate byte copies of matrix, B5_PAT_v1, extended and the six 0C.1 panels. F0 through F6 are extracted matrices. Each _matched file holds identical identifiers, folds and five ratios. F0 screened flags are inherited metadata from 0C.1, unused in F0 estimation. Raw context remains available by id. Input cells from 0C.1 precede the two PAT corrections.
- results/evaluation_splits.csv uses time and firm columns. Every _base model uses the corresponding configuration membership. _screen filters to screened=True within that configuration. omit_* uses F2 membership. F6 has an additional direct contrast against F2. Grouped tests hold out issuers across all years.
- results/model_comparison.csv stores means over trials by model, panel, partition and design. seconds measures model fitting and scoring without metric aggregation. A trial compares newly perturbed copies with all unchanged held-out rows. AP and AUC use tied ranks. P and R at K split boundary ties fractionally. Actual lists and incremental slots use stable ordering for ties. Percent budgets round up separately for each pool. Unchanged rows have unknown financial status.
- results/synthetic_anomaly_results.csv and sensitivity_trials.csv contain counts and individual trials. scenario_scope.csv isolates the six common interventions from added scenarios. matched_screening.csv holds screened test keys constant while changing training membership with models and transforms refitted. scenario_scope reports AP only for supplementary model checks. paired_scores.csv.gz holds the common-panel scores used for company-cluster intervals.
- results/feature_selection.csv uses 0C.1 definitions and support counts. Read with phase_0a1/revised_feature_dictionary.md. core and extended extreme values are preserved. results/feature_dependency_analysis.csv is a chronological training VIF diagnostic. correlation_matrix.csv is a lower-triangle long table with overlap and pair counts.
- results/statistical_deviations.csv provides signed contributions, center, scale and pooled training deciles. For IQR, deviations are zero within the quartiles. Tail records signed empirical percentile deviation. Its displayed median and IQR are context. Peer uses local center and IQR where supported. peer_complete in real_anomaly_rankings.csv indicates whether a full peer reference would be available, including on rows scored by pooled methods.
- results/panel_explanations.csv expands selected statistical outputs across panels. perturbations.csv measures the fall in a novelty score when a transformed feature is reset to its training median. PCA rows instead record squared reconstruction contributions. These comparisons can violate identities and cannot demonstrate cause.
- results/phase_0c3_candidate_cases.csv and example_explanations.json preserve candidate inputs and context. Join the 0C.1 quality ledger on id and feature before interpretation. Blank cells indicate unsupported or inapplicable fields. No history interpolation, imputation or global clipping.
- scripts/data.py verifies prior inputs and constructs panels. models.py implements scoring and interventions. experiment.py performs fitting and selection. history.py, analyze.py, sensitivity.py and review.py produce secondary analyses. figures.py renders seven local figures. integrity.py inventories outputs. Tests check the output snapshot before the final manifest is written.
- The output_hashes inventory excludes itself and the test transcript. The final manifest excludes itself, Python bytecode and Matplotlib font caches. Logs contain per-stage timing and the test transcript is in results/test_results.txt.

The exact seeds and parameters are in scripts/models.py and the report. Names such as IF_signed, Zmax and RidgePlus_cash are case sensitive.
