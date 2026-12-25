# ForensIQ maintenance
- Inspect Git status before work. Preserve unrelated user edits, past research, corrections and immutable dataset versions.
- Branch from the approved baseline for each phase. Keep changes on that branch until review. Never perform destructive Git operations or merge without explicit approval.
- Use plain descriptive commit messages without prefixes. Prefer one commit per completed phase or substantial milestone. Avoid empty, granular or misleading completion commits.
- Update relevant documentation alongside implementation. Run relevant tests and inspect staged changes before committing. Do not mark incomplete or broken work complete.
- Exclude secrets, credentials, raw datasets, local application state, external checkouts, caches, downloaded PDFs, logs and unnecessary large outputs. Track scripts, lightweight results, evidence manifests and reproduction instructions.
- Use D:/ForensIQ as the active workspace. Keep complete private input versions in the ignored .local-data directory; run analytics against that root. Do not copy private issuer-industry mappings or exchange crosswalks over tracked publication extracts. Preserve the local input hash manifest and original archival versions.
- Never push or change remotes without approval. At completion report branch, commits, test outcomes and working-tree status.
