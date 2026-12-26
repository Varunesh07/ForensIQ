# ForensIQ India — Backend (`backend/`)

Lightweight FastAPI modular-monolith backend foundation providing safe, read-only DuckDB access to the frozen Phase 1B–1D Parquet analytical outputs. It performs no model training, no score recalculation, and no SQLite investigation persistence yet (deferred to Phase 2C).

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
    ├── queries.py      # Parameterized DuckDB query functions reusable by Phase 2B routers
    └── schemas.py      # Concise Pydantic response/pagination contracts (NaN/Inf -> null)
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

## Foundational Endpoints (Phase 2A)

- `GET /api/v1/health` — process liveness (`200`).
- `GET /api/v1/ready` — analytical artifact & schema readiness (`200` when ready, `503` otherwise with actionable issues and no local paths).
- `GET /api/v1/metadata` — safe versions, reporting basis (`standalone`), fiscal years, alert categories, review budgets (`5/10/20/50`), snapshot population counts, and limitations (`503` if not ready).

## Reusable Query Functions (`backend/app/queries.py`)

Ready for Phase 2B routers:

- `get_dataset_summary(settings)`
- `list_companies(settings, search=..., basis=..., page=..., page_size=..., sort_by=..., sort_dir=...)`
- `get_observation_by_id(settings, observation_id, basis=...)`
- `get_company_history(settings, symbol, basis=...)`
- `get_primary_queue(settings, budget=..., fy_end_year=..., partition=..., alert_category=..., basis=..., page=..., page_size=..., sort_by=..., sort_dir=...)`
- `get_observation_explanations(settings, observation_id, explanation_type=..., alert_category=..., basis=..., page=..., page_size=...)`
- `get_observation_evidence_links(settings, observation_id, corrected_only=..., basis=..., page=..., page_size=...)`
- `list_quality_withheld(settings, symbol=..., reason=..., fy_end_year=..., basis=..., page=..., page_size=..., sort_by=..., sort_dir=...)`
- `list_historical_cases(settings, symbol=..., outcome_category=..., in_panel_only=..., case_source_phase=..., page=..., page_size=...)`

## Testing

```powershell
# All analytical + backend tests:
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
# Backend foundation tests only:
.\.venv\Scripts\python.exe -B -m unittest tests.test_backend_foundation -v
```

## Phase 2B Continuation

Add thin read-only FastAPI routers exposing the query functions in `backend/app/queries.py` (plus concise detail endpoints for Phase 1B extended ratios and Phase 1C.1/1C.2 diagnostics where needed), reusing `PaginatedResult`, `sanitize_value`, `open_readonly_views`, and `backend/app/errors.py`. Keep SQLite investigation notes/workflow persistence deferred to Phase 2C and frontend UI deferred to Phase 3.
