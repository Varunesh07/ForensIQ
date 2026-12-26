# ForensIQ India — agent handoff

## Current state

ForensIQ is an offline educational financial anomaly investigation prototype in `D:\ForensIQ` on branch `phase-1`.

- **Analytical engine complete (Phases 1A–1D):** `analytics/` — data foundation (`profiling.py`), reusable features (`features/`), statistical scoring and historical indicators (`statistics/`), approved ML diagnostics (`models/`), explainability and evidence integration (`explanations/`), and unified orchestrator (`pipeline.py`). Phase 1D commit: `a3d36e3`.
- **Backend complete (Phases 2A–2C):** `backend/` — lean FastAPI modular monolith with read-only DuckDB Parquet/CSV access, startup/readiness validation, Pydantic JSON-safe schemas, single-user SQLite investigation workspace (`backend/app/investigations/`), and **34 OpenAPI paths / 39 operations** under `/api/v1`.
  - Phase 2A commit: `6598524`
  - Phase 2B commit: `a94b01d`
  - Phase 2C commit title: `Implement investigation persistence and complete backend integration` (verify exact hash with `git log -1 --oneline`).
- **Not started:** Phase 3 (frontend UI).

Read these files first:

- `AGENTS.md`, `README.md`, `RESTORE.md`
- `backend/README.md`, `backend/app/main.py`, `backend/app/routes.py`, `backend/app/investigations/`
- `feasibility/phase_0c3/FINAL_PROJECT_SCOPE.md`, `FINAL_FEATURE_DICTIONARY.md`, `FINAL_MODEL_SPECIFICATION.md`

## Verified Phase 2C baseline

- **SQLite schema v1** (`.local-data/app/investigations.sqlite3`, Git-ignored, overridable via `FORENSIQ_SQLITE_PATH`): `schema_meta`, `investigations` (partial unique index on active `(observation_id, investigation_type)`), `investigation_notes`, and `investigation_activity`. Foreign keys enforced, WAL mode, atomic transactions, idempotent init.
- **Workflow:** statuses `open`, `in_review`, `closed` (closing requires a disposition); dispositions `unusual_financial_behaviour`, `explained_exceptional_event`, `data_quality_or_scope_issue`, `further_investigation_required`, `inconclusive`. Soft archival preserves activity history. Notes and dispositions remain strictly separate from immutable DuckDB analytical outputs, rankings, suggested questions, and historical research cases.
- **Research CSV integrity:** `final_model_roles.csv` (19 rows), `remaining_limitations.csv` (12 rows), and `unsupported_features.csv` (7 rows) verified against Python `csv.DictReader` with **0 cell mismatches**.
- **Combined test suite:** **80 / 80 passed** (`Ran 80 tests in 69.686s — OK`: 60 analytical + 10 Phase 2A + 6 Phase 2B + 4 Phase 2C persistence/E2E suites using temp SQLite files).
- **Live Uvicorn E2E smoke test:** Verified full create → note → update → close → activity → **server restart** persistence on a temp SQLite DB with zero change to the primary top-5 ranking. Persistent-client timings: `2.6–4.1 ms` system, `80–175 ms` DuckDB analytical queries.
- **Codebase size:** 33 analytical files (`6,296` lines) + 15 backend files (`4,333` lines) = `10,629` combined app lines; 10 test files (`2,081` lines); 10 SQL files (`118` lines).

## Local commands

```powershell
git status -sb
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B -m analytics.pipeline --validate-only
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

## Next phase — Phase 3 (when explicitly requested)

Build the frontend UI against `http://127.0.0.1:8000/api/v1` (OpenAPI spec at `/openapi.json`, local CORS preconfigured for `localhost`/`127.0.0.1` ports `3000` and `5173`):

1. **Market Overview** (`/overview`, `/overview/trends`, `/overview/distributions`)
2. **Company Explorer** (`/companies`, `/companies/{id}`, `/history`, `/observations`, `/peers`)
3. **Anomaly Intelligence** (`/anomalies`, `/anomalies/{id}`, `/explanations`, `/models`, `/questions`)
4. **Data-Quality Centre** (`/data-quality`, `/data-quality/observations`, `/corrections`)
5. **Investigation Workspace** (`/investigations`, notes CRUD, activity log)
6. **Research & Evaluation** (`/research/summary`, `/models`, `/experiments`, `/limitations`)

Keep primary tail rank vs. filtered position, tie groups, pooled fallback vs. industry reference, null unsupported RidgePlus estimates, unranked withheld rows, suggested questions, historical cases, and user-authored notes visually distinct. Do not modify analytical outputs, retrain models, or expose restricted metadata.
