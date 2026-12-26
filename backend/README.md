# ForensIQ India — Backend (`backend/`)

Lightweight FastAPI modular-monolith backend providing safe, read-only DuckDB access to the frozen Phase 1B–1D Parquet analytical outputs and approved Phase 0C.3 research CSVs. It performs no model training, no score recalculation, and no SQLite investigation persistence yet (deferred to Phase 2C).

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
    └── schemas.py           # Concise Pydantic response/pagination contracts (NaN/Inf -> null)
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
- `FORENSIQ_CORS_ORIGINS` — comma-separated allowed browser origins (defaults to `http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173`).

## API Endpoints (29 Routes under `/api/v1`)

All endpoints return JSON with `NaN`/`Infinity` sanitized to `null`, explicit pagination (`page`, `page_size`), bounded sorting, and no local filesystem paths or restricted issuer-industry labels. Full parameter and schema specs are served live at `/openapi.json` and `/docs`.

- **System:** `GET /health`, `GET /ready`, `GET /metadata`
- **Overview:** `GET /overview`, `GET /overview/trends`, `GET /overview/distributions`
- **Company Explorer:** `GET /companies`, `GET /companies/{company_id}`, `GET /companies/{company_id}/history`, `GET /companies/{company_id}/observations`, `GET /companies/{company_id}/peers`
- **Anomaly Intelligence:** `GET /anomalies` (preserves `global_rank`/`rank` plus separate `filtered_position`), `GET /anomalies/{observation_id}`, `GET /anomalies/{observation_id}/explanations`, `GET /anomalies/{observation_id}/models`, `GET /anomalies/{observation_id}/questions`
- **Observations & Evidence:** `GET /observations/{observation_id}`, `GET /observations/{observation_id}/evidence`, `GET /evidence/{evidence_link_id}`
- **Data-Quality Centre:** `GET /data-quality`, `GET /data-quality/observations`, `GET /data-quality/observations/{observation_id}`, `GET /data-quality/corrections`
- **Historical Case Library:** `GET /cases`, `GET /cases/{case_id}`
- **Research & Evaluation:** `GET /research/summary`, `GET /research/models`, `GET /research/experiments`, `GET /research/limitations`

## Testing

```powershell
# All analytical + backend tests (76 tests):
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
# Backend tests only (Phase 2A + 2B, 16 tests):
.\.venv\Scripts\python.exe -B -m unittest tests.test_backend_foundation tests.test_backend_apis -v
```

## Phase 2C Continuation

Add SQLite persistence for editable analyst investigation notes, review statuses, and dispositions (kept strictly separate from immutable analytical Parquet tables and deterministic `investigation_questions`). Keep frontend UI deferred to Phase 3.
