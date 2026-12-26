# ForensIQ India — agent handoff

## Current state

ForensIQ is an offline educational financial anomaly investigation prototype in `D:\ForensIQ` on branch `phase-1`.

- **Analytical engine complete (Phases 1A–1D):** `analytics/` — data foundation (`profiling.py`), reusable features (`features/`), statistical scoring and historical indicators (`statistics/`), approved ML diagnostics (`models/`), explainability and evidence integration (`explanations/`), and unified orchestrator (`pipeline.py`). Phase 1D commit: `a3d36e3`.
- **Backend complete (Phases 2A–2C):** `backend/` — lean FastAPI modular monolith with read-only DuckDB Parquet/CSV access, startup/readiness validation, Pydantic JSON-safe schemas, single-user SQLite investigation workspace (`backend/app/investigations/`), and **34 OpenAPI paths / 39 operations** under `/api/v1`.
  - Phase 2A commit: `6598524`
  - Phase 2B commit: `a94b01d`
  - Phase 2C commit title: `Implement investigation persistence and complete backend integration` (verify exact hash with `git log -1 --oneline`).
- **Frontend core complete (Phase 3A):** `frontend/` — React 19 + Vite + JavaScript + Tailwind CSS v4 + React Router + Plotly (`plotly.js-basic-dist-min`) + Lucide. Implements Overview, Companies (list + detail with single configurable history chart and peer/pooled comparison), and Anomalies (ranked queue preserving global rank vs. filtered position + detail view with explanations, statistical tabs, Isolation Forest diagnostics, RidgePlus conditional chart/withholding, evidence preview, suggested questions, and "Start Investigation" hook). Commit title: `Implement core financial analytics frontend`.
- **Not started:** Phase 3B pages (Data Quality Centre, Investigation Workspace, Research & Evaluation — currently clearly labelled Phase 3B placeholders).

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
# Frontend (separate terminal):
cd frontend; npm test; npm run build; npm run dev
```

## Next phase — Phase 3B (when explicitly requested)

Replace the three Phase 3B placeholder routes in `frontend/src/App.jsx` using the existing `/api/v1` backend:

1. **Data Quality Centre** (`/data-quality`, `/data-quality/observations`, `/data-quality/observations/{id}`, `/data-quality/corrections`) — keep the 53 withheld rows unranked and separate from the anomaly queue.
2. **Investigation Workspace** (`/investigations`, notes CRUD, activity log, archival) — connect directly to SQLite persistence and link cleanly from Anomaly Detail's "Start Investigation" action.
3. **Research & Evaluation** (`/research/summary`, `/models`, `/experiments`, `/limitations`, `/cases`, `/cases/{id}`) — distinguish synthetic injection metrics from real-world fraud accuracy and label archived cases `automatic_new_investigation: false`.

Reuse `frontend/src/api/client.js`, `frontend/src/components/UI.jsx`, and `frontend/src/utils/format.js`. Do not modify analytical outputs or retrain models.
