# ForensIQ India — agent handoff

## Current state

ForensIQ is an offline educational financial anomaly investigation prototype in `D:\ForensIQ` on branch `phase-1`.

- **Analytical engine complete (Phases 1A–1D):** `analytics/` — data foundation (`profiling.py`), reusable features (`features/`), statistical scoring and historical indicators (`statistics/`), approved ML diagnostics (`models/`), explainability and evidence integration (`explanations/`), and unified orchestrator (`pipeline.py`). Phase 1D commit: `a3d36e3`.
- **Backend read-only analytical API complete (Phases 2A–2B):** `backend/` — lean FastAPI modular monolith with read-only DuckDB Parquet/CSV access, startup/readiness validation, Pydantic JSON-safe schemas, and **29 documented OpenAPI routes** under `/api/v1` (system, overview, company explorer, anomaly intelligence, model diagnostics, general observation details, source evidence, data-quality centre, historical case library, and research/evaluation). Phase 2A commit: `6598524`. Phase 2B commit title: `Implement financial analytics and investigation APIs`. Use `git log -1 --oneline` and `git status -sb` to verify exact hash and status.
- **Not started:** Phase 2C (SQLite investigation persistence) and Phase 3 (frontend UI).

Read these files first:

- `AGENTS.md`, `README.md`, `RESTORE.md`
- `backend/README.md`, `backend/app/config.py`, `backend/app/database.py`, `backend/app/queries.py`, `backend/app/schemas.py`
- `analytics/CHECKPOINT.md`, `analytics/README.md`
- `feasibility/phase_0c3/FINAL_PROJECT_SCOPE.md`, `FINAL_FEATURE_DICTIONARY.md`, `FINAL_MODEL_SPECIFICATION.md`

## Verified Phase 2A baseline

- Dependencies pinned in `backend/requirements.txt` (`fastapi==0.168.5`, `uvicorn==0.58.0`, `pydantic==2.14.4`, `httpx==0.29.0`); all existing analytical pins in `analytics/requirements.txt` remain unchanged.
- Startup validation checks 5 manifests, cross-phase versions, 15 allowlisted Parquet tables, required columns, primary-key integrity, and current snapshot counts (`1082` extended / `335` companies / `1029` core / `412` reference-only / `617` scored / `53` quality-withheld / `617` IF / `601` Ridge supported / `16` Ridge unsupported / WC `9/12/6/5` / `27` historical cases).
- DuckDB concurrency: fresh short-lived in-memory connection per call (`open_readonly_views`) with allowlisted read-only Parquet views strictly under the configured private data root. No arbitrary SQL, no user-controlled paths, parameterized filters, allowlisted `ORDER BY`, `NaN`/`Inf` sanitized to JSON `null`, and private issuer-industry mappings / local paths excluded from API responses.
- Full test suite: **76/76 passed** (60 analytical Phase 1A–1D regressions + 10 Phase 2A backend foundation tests + 6 Phase 2B API integration suites covering all 29 routes).
- Live Uvicorn HTTP smoke test passed: 25 representative routes returned `200` with zero local path leaks (`~270–390 ms` per unpooled loopback request, `~20–120 ms` DuckDB query overhead above baseline loopback).

## Local commands

```powershell
git status -sb
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B -m analytics.pipeline --validate-only
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

## Next phase — Phase 2C (when explicitly requested)

Add SQLite persistence under `.local-data/` (Git-ignored!) for analyst investigation workflow state (review status, editable notes, disposition reasons, unresolved questions, optional watchlist) keyed by stable observation `id`. Keep user-authored workflow state strictly separate from immutable analytical Parquet outputs and deterministic `investigation_questions`. Do not modify analytical outputs, expose restricted industry mappings, or begin frontend implementation without explicit approval.
