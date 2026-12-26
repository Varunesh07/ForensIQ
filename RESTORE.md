# Local research inputs through 0C.2

The Git baseline preserves code and small outputs. BASELINE_INPUTS.csv lists excluded binaries and bulk tables by original path, size and SHA-256. Preserve local phase ZIPs and data separately. Byte fidelity matters for research manifests, so Git line conversion is disabled.

Restore data/raw/Phddata as a separate checkout of https://github.com/PhdSatyam/Phddata at 51a6909436220536e7aedf91bcf1d3624b80776c. Restore data/raw/nse.csv from the archived Nifty 500 snapshot. feasibility/scripts/acquire.py specifies its URL and hash. A new index may differ. Do not overwrite snapshots.

Use the original local archives ForensIQ_Phase_0A.zip through ForensIQ_Phase_0C2.zip to restore matching paths into feasibility, checking archive prefixes. For issuer PDFs use the corresponding phase evidence_manifest.csv and acquisition logs with the original URLs. Verify hashes before use. Extracted text is reproducible using the phase PDF utilities. If a document is no longer available mark it unavailable. For exact experiments prefer archived outputs. In a separate copy follow the phase reports in order, using each phase's requirements.txt, the 0A audit procedure, 0A.1 and 0B scripts/run.py, 0C.1 recover.py and 0C.2 scripts/run.py. Runtime logs, temporary intermediates and local credentials are intentionally omitted.

## Public publication copy

The original Phase 0A.1 exchange crosswalk is intentionally local-only: `feasibility/phase_0a1/expanded_universe.csv`. Recover it from the private verified archive, or reconstruct it within an authorized local workspace using the original pinned financial inputs and archived `feasibility/phase_0a1/evidence/equity.csv`, `total.csv`, `micro.csv` and `data/raw/nse.csv`. The existing `feasibility/phase_0a1/scripts/recover.py` builds the crosswalk when its archived prerequisites are present. Run the full historical workflow only in the preserved private research workspace. No current exchange snapshot should replace the archived inputs.

The public copies of issuer-level research tables and explanation JSONs deliberately have blank industry fields. See `PUBLICATION_REDACTIONS.csv` for affected file versions, original SHA-256 and public SHA-256. Keep exact original datasets in a separate authorized private data root. Do not overwrite the public tracked extracts or stage private replacements. Historical manifests validate the exact private versions, and their hashes are intentionally retained.

The consolidated active workspace is D:/ForensIQ. The ignored `.local-data/` directory mirrors the complete Phase 1A catalog inputs and the original versions of the redacted research artifacts. Its `LOCAL_INPUT_SHA256.csv` records the verified original file hashes. The existing raw data, exchange crosswalk and evidence remain in their legacy local paths. The original full research workspace is also preserved in D:/ForensIQ_Publication_Backup/workspace. The public publication copy and the verified backup remain separate and unchanged.

The analytics runner automatically uses `.local-data/` when present. Generated outputs are written under `.local-data/analytics/` (`outputs/`, `phase_1b/`, `phase_1c1/`, `phase_1c2/`, and `phase_1d/`). From `D:\ForensIQ` run:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B -m analytics.pipeline --validate-only
# Rebuild individual stages or the full Phase 1A-1D engine:
.\.venv\Scripts\python.exe -B -m analytics.profiling
.\.venv\Scripts\python.exe -B -m analytics.features.pipeline
.\.venv\Scripts\python.exe -B -m analytics.statistics.pipeline
.\.venv\Scripts\python.exe -B -m analytics.models.pipeline
.\.venv\Scripts\python.exe -B -m analytics.explanations.pipeline
.\.venv\Scripts\python.exe -B -m analytics.pipeline --stages all
```

The single-user backend investigation workspace stores its local SQLite database at `.local-data/app/investigations.sqlite3` (overridable via `FORENSIQ_SQLITE_PATH`). It is initialized idempotently on backend startup and excluded from Git; back it up separately to preserve analyst notes and review history.

To run the complete frontend locally alongside the backend, use `.\start_forensiq.ps1` (validates prerequisites and serves `frontend/dist` if built, or falls back to Vite dev mode; use `-Dev` or `-CheckOnly` as needed). Manually, copy `frontend/.env.example` to `frontend/.env.local` if customizing `VITE_API_BASE_URL`, run `npm install` and `npm run build` inside `frontend/`, then serve `npm run preview` while Uvicorn runs on `127.0.0.1:8000`.

If rebuilding the local input mirror, restore the catalog paths from `analytics/data_catalog.py` and the original paths listed in `PUBLICATION_REDACTIONS.csv` from the verified private workspace into `.local-data/`, preserving their repository-relative paths. Restore the original issuer JSON directory used by the catalog and the archived exchange inputs only from authorized local sources. Verify exact input hashes against the archive manifests. `FORENSIQ_ROOT` or `--root` can select a different complete private input root. Run older historical scripts requiring their original relative paths in the preserved private research workspace.

Other users must supply appropriately authorized data. The precomputed industry aggregates in the public tree come from the preserved original workflow. The public row-level extracts preserve financial amounts, results and feature eligibility but omit issuer-industry mappings. Keep private input versions and regenerated local outputs in ignored directories; never stage them over the public extracts.
