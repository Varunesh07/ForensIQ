# ForensIQ India — Backend (`backend/`)

Lightweight FastAPI modular-monolith backend providing safe, read-only DuckDB access to the frozen Phase 1B–1D Parquet analytical outputs and approved Phase 0C.3 research CSVs, plus a single-user local SQLite investigation workspace (`backend/app/investigations/`). It performs no model training, no score recalculation, and no multi-user authentication.

## Architecture

```text
backend/
├── __init__.py
├── requirements.txt    # Pinned FastAPI/Uvicorn/Pydantic/httpx versions
├── README.md
└── app/
    ├── __init__.py
    ├── config.py       # Settings, private data root resolution, CORS origins, allowlisted analytical tables
    ├── database.py     # Per-request in-memory DuckDB read-only Parquet views & startup validation
    ├── errors.py       # Consistent JSON error responses without path/traceback leaks
    ├── main.py         # FastAPI app factory, lifespan startup checks, /api/v1/{health,ready,metadata}
    ├── queries.py           # Phase 2A reusable parameterized DuckDB query functions
    ├── queries_analytics.py # Phase 2B domain queries (overview, explorer, anomalies, quality, research)
    ├── routes.py            # Thin read-only FastAPI APIRouter mounted at /api/v1
    ├── schemas.py           # Concise Pydantic response/pagination contracts (NaN/Inf -> null)
    └── investigations/      # Phase 2C single-user SQLite workspace (WAL, FK-enforced, schema v1)
        ├── __init__.py
        ├── database.py      # Idempotent schema init, versioning, transaction helpers
        ├── schemas.py       # Request/response contracts and workflow status/disposition enums
        ├── queries.py       # Transactional CRUD, notes, activity history, DuckDB context join
        └── routes.py        # /api/v1/investigations endpoints
```

- **DuckDB connection strategy:** Each query opens a fresh short-lived in-memory DuckDB connection (`open_readonly_views`) and creates read-only views over allowlisted Parquet paths strictly under the configured private data root (`analytics.config.project_root()`, defaulting to `.local-data/` or `FORENSIQ_ROOT`). This avoids sharing mutable DuckDB connections across concurrent FastAPI threads while keeping latency low.
- **Safety:** Zero arbitrary SQL execution, zero user-supplied filesystem paths, strict allowlists for `ORDER BY` columns and directions, parameterized `?` placeholders for filter values, non-finite floats sanitized to JSON `null`, and explicit local-development CORS origins (`FORENSIQ_CORS_ORIGINS`). Private issuer-industry mappings and absolute local paths are omitted from API responses.
- **Startup & readiness:** `lifespan` runs `validate_analytical_data(settings)` against required manifests, cross-phase versions, Parquet column schemas, primary-key uniqueness/non-nullability, and current snapshot invariants (`1082/335/1029/412/617/53/617/601/16/9/12/6/5/27`). No data regeneration or model training occurs at startup.

## Installation

Keep existing analytical pins in `analytics/requirements.txt` unchanged. From the repository root:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
```

## Run Locally

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Interactive OpenAPI documentation is available at `http://127.0.0.1:8000/docs` and `http://127.0.0.1:8000/openapi.json`.

Override configuration via environment variables when needed:

- `FORENSIQ_ROOT` — alternate authorized private input/output root (defaults to `.local-data/`).
- `FORENSIQ_SQLITE_PATH` — path to the local investigation SQLite database (defaults to `<FORENSIQ_ROOT>/app/investigations.sqlite3`, Git-ignored; back up this file to preserve analyst notes and review history).
- `FORENSIQ_CORS_ORIGINS` — comma-separated allowed browser origins (defaults to `http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173`).

> **Security notice:** This is a single-user local prototype with no authentication or RBAC. Always bind to `127.0.0.1` in local use and do not expose it publicly without adding authentication and transport security.

## API Endpoints (34 OpenAPI Paths / 39 Operations under `/api/v1`)

All endpoints return JSON with `NaN`/`Infinity` sanitized to `null`, explicit pagination (`page`, `page_size`), bounded sorting, and no local filesystem paths or restricted issuer-industry labels. Full parameter and schema specs are served live at `/openapi.json` and `/docs`.

- **System:** `GET /health`, `GET /ready`, `GET /metadata`
- **Overview:** `GET /overview`, `GET /overview/trends`, `GET /overview/distributions`
- **Company Explorer:** `GET /companies`, `GET /companies/{company_id}`, `GET /companies/{company_id}/history`, `GET /companies/{company_id}/observations`, `GET /companies/{company_id}/peers`
- **Anomaly Intelligence:** `GET /anomalies` (preserves `global_rank`/`rank` plus separate `filtered_position`), `GET /anomalies/{observation_id}`, `GET /anomalies/{observation_id}/explanations`, `GET /anomalies/{observation_id}/models`, `GET /anomalies/{observation_id}/questions`
- **Observations & Evidence:** `GET /observations/{observation_id}`, `GET /observations/{observation_id}/evidence`, `GET /evidence/{evidence_link_id}`
- **Data-Quality Centre:** `GET /data-quality`, `GET /data-quality/observations`, `GET /data-quality/observations/{observation_id}`, `GET /data-quality/corrections`
- **Historical Case Library:** `GET /cases`, `GET /cases/{case_id}`
- **Research & Evaluation:** `GET /research/summary`, `GET /research/models`, `GET /research/experiments`, `GET /research/limitations`
- **Investigations (SQLite, single-user):**
  - `POST /investigations`, `GET /investigations`, `GET /investigations/{investigation_id}`, `PATCH /investigations/{investigation_id}`, `DELETE /investigations/{investigation_id}` (soft archive)
  - `GET /investigations/{investigation_id}/notes`, `POST /investigations/{investigation_id}/notes`, `PATCH /investigations/{investigation_id}/notes/{note_id}`, `DELETE /investigations/{investigation_id}/notes/{note_id}`
  - `GET /investigations/{investigation_id}/activity`

### Investigation Workflow Decisions
- **Statuses:** `open`, `in_review`, `closed` (closing requires a valid `review_disposition`).
- **Dispositions:** `unusual_financial_behaviour`, `explained_exceptional_event`, `data_quality_or_scope_issue`, `further_investigation_required`, `inconclusive`. (No fraud-confirmed or default-prediction dispositions.)
- **Eligibility:** `financial_anomaly` accepts only `scored_candidate` observations; `quality_review` accepts only `quality_withheld` observations; `reference_only` rows cannot be turned into investigations. Duplicate active `(observation_id, investigation_type)` returns `409 Conflict`.
- **Separation:** Analyst notes (`is_verified_evidence: false`) and dispositions (`is_user_authored_state: true`) never modify DuckDB analytical outputs, rankings, automated explanations, or historical case findings. Activity history is logged in the same SQLite transaction as each mutation and is not claimed tamper-proof.

## Testing

```powershell
# Complete fresh combined test suite (80 tests: 60 analytical + 20 backend):
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
# Backend tests only (20 tests):
.\.venv\Scripts\python.exe -B -m unittest tests.test_backend_foundation tests.test_backend_apis tests.test_investigations -v
```

Automated tests always use temporary SQLite files and never touch the user's local database.

## Phase 3 Frontend Handoff

Consume the API at `http://127.0.0.1:8000/api/v1` (CORS allows `localhost`/`127.0.0.1` ports `3000` and `5173`). Use `/openapi.json` for exact request/response schemas and build the six MVP views: Market Overview, Company Explorer, Anomaly Intelligence, Data-Quality Centre, Investigation Workspace, and Research & Evaluation. Keep primary tail rank, tie notes, pooled-fallback labels, null out-of-support RidgePlus estimates, unranked quality items, suggested questions, historical cases, and user-authored notes visually distinct.
