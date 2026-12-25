# ForensIQ India

An explainable financial anomaly screening and investigation prototype. Research through Phase 0C.3 is on `main`. The `phase-1` branch implements the complete offline analytical engine across Phases 1A–1D: DuckDB data foundation (`analytics/profiling.py`), reusable financial features (`analytics/features/`), statistical scoring and historical context (`analytics/statistics/`), approved ML diagnostics (`analytics/models/`), structured financial explainability and evidence linkage (`analytics/explanations/`), and unified orchestration (`analytics/pipeline.py`).

## Data attribution and local reproduction

Financial statement data is adapted from PhdSatyam's [NSE annual report data, pinned snapshot](https://github.com/PhdSatyam/Phddata/tree/51a6909436220536e7aedf91bcf1d3624b80776c). The upstream [license](https://github.com/PhdSatyam/Phddata/blob/51a6909436220536e7aedf91bcf1d3624b80776c/LICENSE) identifies extracted data as [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and upstream site code as MIT. ForensIQ filtered and normalized financial records, investigated source discrepancies, applied versioned corrections, calculated ratios and experimental statistics, and prepared SQL profiling outputs. Preserve the creator credit, source and license link and identify changes when sharing the adapted data. The upstream data license does not grant a license to the ForensIQ project code. A code license has not yet been selected by the project owner.

NSE exchange metadata and underlying issuer reports have separate rights. Redistribution permission for the exchange-derived inputs has not been established. The complete exchange crosswalk and original issuer-level industry assignments were withheld from this publication copy. Ordinary financial values, computed ratios, saved aggregate results and historical evidence references are retained. Source inputs and archived full versions stay in private local storage. See [NSE Data Sharing & Usage Policy](https://www.nseindia.com/static/market-data/nse-data-policy).

The [publication redaction manifest](PUBLICATION_REDACTIONS.csv) identifies each modified historical file by original and public SHA-256. The original research manifests continue to fingerprint exact private historical inputs. Blanked industry values in the public extracts are deliberate omissions. The saved industry aggregates document the original local runs. For full industry profiling and historical parity use the authorized, exact local inputs described in [RESTORE.md](RESTORE.md).

On the `phase-1` branch, [analytics/README.md](analytics/README.md) and [analytics/CHECKPOINT.md](analytics/CHECKPOINT.md) describe implementation, output schemas, and testing. The proposed core population is provisional. The platform is intended for investigation and educational demonstration, not fraud detection, credit-risk scoring, or automated decisions.

## Local development

D:/ForensIQ is the active development workspace. Complete authorized financial inputs, including issuer-industry assignments and the original versioned corrections, reside in the Git-ignored `.local-data/` input root. The analytics runner selects it automatically and stores regenerated outputs there. Explicit `--root` and `FORENSIQ_ROOT` settings remain available for alternate authorized inputs.

Tracked extracts and the recorded output summaries are the publication versions. Keep complete exchange metadata, original private extracts, raw inputs and generated local outputs out of commits. See [RESTORE.md](RESTORE.md) for local restoration and verification. Phases 1A, 1B, 1C.1, 1C.2, and 1D are complete. Run the complete engine or verify existing outputs via:

```powershell
.\.venv\Scripts\python.exe -B -m analytics.pipeline --validate-only
.\.venv\Scripts\python.exe -B -m analytics.pipeline --stages all
```

The next development milestone is Phase 2 (backend/API and investigation UI consuming the Phase 1D Parquet outputs).
