# Local research inputs through 0C.2

The Git baseline preserves code and small outputs. BASELINE_INPUTS.csv lists excluded binaries and bulk tables by original path, size and SHA-256. Preserve local phase ZIPs and data separately. Byte fidelity matters for research manifests, so Git line conversion is disabled.

Restore data/raw/Phddata as a separate checkout of https://github.com/PhdSatyam/Phddata at 51a6909436220536e7aedf91bcf1d3624b80776c. Restore data/raw/nse.csv from the archived Nifty 500 snapshot. feasibility/scripts/acquire.py specifies its URL and hash. A new index may differ. Do not overwrite snapshots.

Use the original local archives ForensIQ_Phase_0A.zip through ForensIQ_Phase_0C2.zip to restore matching paths into feasibility, checking archive prefixes. For issuer PDFs use the corresponding phase evidence_manifest.csv and acquisition logs with the original URLs. Verify hashes before use. Extracted text is reproducible using the phase PDF utilities. If a document is no longer available mark it unavailable. For exact experiments prefer archived outputs. In a separate copy follow the phase reports in order, using each phase's requirements.txt, the 0A audit procedure, 0A.1 and 0B scripts/run.py, 0C.1 recover.py and 0C.2 scripts/run.py. Runtime logs, temporary intermediates and local credentials are intentionally omitted.

## Public publication copy

The original Phase 0A.1 exchange crosswalk is intentionally local-only: `feasibility/phase_0a1/expanded_universe.csv`. Recover it from the private verified archive, or reconstruct it within an authorized local workspace using the original pinned financial inputs and archived `feasibility/phase_0a1/evidence/equity.csv`, `total.csv`, `micro.csv` and `data/raw/nse.csv`. The existing `feasibility/phase_0a1/scripts/recover.py` builds the crosswalk when its archived prerequisites are present. Run the full historical workflow only in the preserved private research workspace. No current exchange snapshot should replace the archived inputs.

The public copies of issuer-level research tables and explanation JSONs deliberately have blank industry fields. See `PUBLICATION_REDACTIONS.csv` for affected file versions, original SHA-256 and public SHA-256. Keep exact original datasets in a separate authorized private data root. Do not overwrite the public tracked extracts or stage private replacements. Historical manifests validate the exact private versions, and their hashes are intentionally retained.

For full Phase 1A reproduction from the sanitized code checkout, set `FORENSIQ_ROOT` to the authorized original workspace or verified private backup and choose an independent output directory. For example in PowerShell:

```powershell
$env:FORENSIQ_ROOT = 'D:\ForensIQ_Publication_Backup\workspace'
D:\ForensIQ\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
D:\ForensIQ\.venv\Scripts\python.exe -B -m analytics.profiling --output D:\ForensIQ_Publication_Backup/verification_outputs
```

These paths illustrate the local development layout. Other users must supply appropriately authorized data. The precomputed industry aggregates in the public tree come from the preserved original workflow. The public row-level extracts preserve financial amounts, results and feature eligibility but omit issuer-industry mappings.
