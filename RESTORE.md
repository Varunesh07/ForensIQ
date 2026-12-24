# Local research inputs through 0C.2

The Git baseline preserves code and small outputs. BASELINE_INPUTS.csv lists excluded binaries and bulk tables by original path, size and SHA-256. Preserve local phase ZIPs and data separately. Byte fidelity matters for research manifests, so Git line conversion is disabled.

Restore data/raw/Phddata as a separate checkout of https://github.com/PhdSatyam/Phddata at 51a6909436220536e7aedf91bcf1d3624b80776c. Restore data/raw/nse.csv from the archived Nifty 500 snapshot. feasibility/scripts/acquire.py specifies its URL and hash. A new index may differ. Do not overwrite snapshots.

Use the original local archives ForensIQ_Phase_0A.zip through ForensIQ_Phase_0C2.zip to restore matching paths into feasibility, checking archive prefixes. For issuer PDFs use the corresponding phase evidence_manifest.csv and acquisition logs with the original URLs. Verify hashes before use. Extracted text is reproducible using the phase PDF utilities. If a document is no longer available mark it unavailable. For exact experiments prefer archived outputs. In a separate copy follow the phase reports in order, using each phase's requirements.txt, the 0A audit procedure, 0A.1 and 0B scripts/run.py, 0C.1 recover.py and 0C.2 scripts/run.py. Runtime logs, temporary intermediates and local credentials are intentionally omitted.
