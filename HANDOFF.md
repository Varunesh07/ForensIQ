# ForensIQ India — agent handoff

## Current state

ForensIQ is an offline educational financial anomaly investigation prototype in `D:\ForensIQ` on branch `phase-1`.

- **Analytical engine complete (Phases 1A–1D):** `analytics/` — data foundation (`profiling.py`), reusable features (`features/`), statistical scoring and historical indicators (`statistics/`), approved ML diagnostics (`models/`), explainability and evidence integration (`explanations/`), and unified orchestrator (`pipeline.py`). Phase 1D commit: `a3d36e3`.
- **Backend foundation complete (Phase 2A):** `backend/` — lean FastAPI modular monolith with read-only DuckDB Parquet access, startup/readiness validation, Pydantic JSON-safe schemas, 9 reusable parameterized query functions, and foundational endpoints (`GET /api/v1/health`, `/api/v1/ready`, `/api/v1/metadata`). Commit title: `Implement FastAPI foundation and analytical data access`. Use `git log -1 --oneline` and `git status -sb` to verify exact hash and status.
- **Not started:** Phase 2B (analytical API routers), Phase 2C (SQLite investigation persistence), and Phase 3 (frontend UI).

Read these files first:

- `AGENTS.md`, `README.md`, `RESTORE.md`
- `backend/README.md`, `backend/app/config.py`, `backend/app/database.py`, `backend/app/queries.py`, `backend/app/schemas.py`
- `analytics/CHECKPOINT.md`, `analytics/README.md`
- `feasibility/phase_0c3/FINAL_PROJECT_SCOPE.md`, `FINAL_FEATURE_DICTIONARY.md`, `FINAL_MODEL_SPECIFICATION.md`

## Verified Phase 2A baseline

- Dependencies pinned in `backend/requirements.txt` (`fastapi==0.168.5`, `uvicorn==0.58.0`, `pydantic==2.14.4`, `httpx==0.29.0`); all existing analytical pins in `analytics/requirements.txt` remain unchanged.
- Startup validation checks 5 manifests, cross-phase versions, 15 allowlisted Parquet tables, required columns, primary-key integrity, and current snapshot counts (`1082` extended / `335` companies / `1029` core / `412` reference-only / `617` scored / `53` quality-withheld / `617` IF / `601` Ridge supported / `16` Ridge unsupported / WC `9/12/6/5` / `27` historical cases).
- DuckDB concurrency: fresh short-lived in-memory connection per call (`open_readonly_views`) with allowlisted read-only Parquet views strictly under the configured private data root. No arbitrary SQL, no user-controlled paths, parameterized filters, allowlisted `ORDER BY`, `NaN`/`Inf` sanitized to JSON `null`, and private issuer-industry mappings / local paths excluded from API responses.
- Full test suite: **70/70 passed** (60 analytical Phase 1A–1D regressions + 10 Phase 2A backend tests).
- Live Uvicorn HTTP smoke test passed: `/api/v1/health` (`200`), `/api/v1/ready` (`200`, `checked_tables: 15`), `/api/v1/metadata` (`200`), `/openapi.json` (`200`).

## Local commands

```powershell
git status -sb
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B -m analytics.pipeline --validate-only
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

## Next phase — Phase 2B (when explicitly requested)

Add thin read-only FastAPI routers under `backend/app/` exposing the reusable query functions in `backend/app/queries.py` (dataset overview, company list/search & history, primary investigation queue preserving exact empirical-tail rank/tie order, observation details, explanations & evidence links, separate unranked quality-withheld queue, and historical cases). Add focused HTTP endpoint tests, keep private paths and restricted industry mappings out of responses, keep SQLite notes/workflow persistence deferred to Phase 2C, and do not modify analytical outputs or retrain models.
