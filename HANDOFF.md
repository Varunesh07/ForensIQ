# ForensIQ India — agent handoff

## Current state

ForensIQ is an offline educational financial anomaly investigation prototype in `D:\ForensIQ` on branch `phase-1`. **All core application phases (1A–3B) are complete:**

- **Analytical engine (Phases 1A–1D):** `analytics/` — DuckDB data foundation, 26+7 feature registry, frozen-reference statistical scoring & historical indicators, approved ML diagnostics (signed Isolation Forest + RidgePlus cash), structured explainability & evidence integration, and unified orchestrator (`analytics/pipeline.py`). Phase 1D commit: `a3d36e3`.
- **Backend (Phases 2A–2C):** `backend/` — FastAPI modular monolith with read-only DuckDB Parquet/CSV access, single-user SQLite investigation workspace (`.local-data/app/investigations.sqlite3`, schema v1), and **34 OpenAPI paths / 39 operations** under `/api/v1`. Commits: `6598524` (2A), `a94b01d` (2B), `3515423` (2C).
- **Frontend (Phases 3A–3B):** `frontend/` — React 19 + Vite + JavaScript + Tailwind CSS v4 + React Router + Plotly (`plotly.js-basic-dist-min`) + Lucide. All **6 navigation pages** complete with zero placeholders:
  - `Overview`, `Companies` (+ detail with configurable history chart & peer/pooled table), `Anomalies` (+ detail with statistical tabs, IF diagnostics, RidgePlus conditional bar chart / withholding, evidence, questions, and `Start Investigation`).
  - `Data Quality` (53 unranked withheld rows, reason/feature/provenance summaries, restriction detail + `EvidenceTable`, `Start Quality Review`, 14 versioned corrections incl. Astra `C3_TR_v1` holds).
  - `Investigations` (create/list/filter, status & disposition workflow, plain-text notes CRUD, soft archival, activity log, linked read-only DuckDB context, duplicate conflict link).
  - `Research` (methodology, cash regression MAE/RMSE/R², configurable synthetic model-comparison bar chart, 27-record Historical Case Library, model roles, deferred features & limitations).
  - Phase 3A commit: `7907159`. Phase 3B commit title: `Complete financial investigation and research frontend` (check `git log -1 --oneline`).

## Verified Phase 3B baseline

- **CORS fix:** Updated `CORSMiddleware` `allow_methods` in `backend/app/main.py` to include `POST`, `PATCH`, `DELETE` alongside `GET` and `OPTIONS` (caught during live browser QA), with regression check added to `tests/test_backend_foundation.py`.
- **Tests:** **80 / 80** analytical + backend tests passed (`unittest`), **4 / 4** frontend formatting/label tests passed (`node --test`), `vite build` succeeded cleanly.
- **Live E2E browser validation:** All 6 pages and full mutation workflow verified on `http://127.0.0.1:5173` against live FastAPI on `127.0.0.1:8000` (temp SQLite DB): create `E2E_2025` anomaly investigation → add/edit note → `in_review` → close-without-disposition error → close with `explained_exceptional_event` → hard reload persistence → duplicate `409` link → create `ITC_2025` quality review → delete note → archive → filter list incl. archived → unchanged top-5 ranking → mobile `390×844` layout.

## Local commands

```powershell
# Backend (localhost only, 127.0.0.1:8000):
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
# Frontend (127.0.0.1:5173):
cd frontend; npm install; npm run dev
# Tests & production build:
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
cd frontend; npm test; npm run build
# Validate analytical outputs without rebuilding:
.\.venv\Scripts\python.exe -B -m analytics.pipeline --validate-only
```

## Remaining limitations & Phase 4 handoff

- Single-user local prototype: **no authentication, RBAC, or multi-user support** — bind backend to `127.0.0.1` only.
- Retrospective screening without filing-date availability; synthetic injection metrics are not real-world fraud accuracy; 264 pooled fallback rows are non-industry; 16 out-of-support RidgePlus predictions remain null; 15,358 / 15,862 provenance links lack a linked source document; Astra `C3_TR_v1` receivables overrides remain held.
- Minor known items: Vite chunk-size warning for bundled `plotly.js-basic-dist-min` (~493 kB gzip); Starlette `httpx2` deprecation warning in `TestClient`; navigating directly to `/anomalies?budget=5` does not pre-hydrate the `budget` filter state from the URL query string.
- Phase 4 (when explicitly requested) can cover final documentation polish, reproducible demo/packaging verification, optional URL query-param sync, and any owner-selected license decision. Do not modify historical research artifacts, retrain models, or expose private datasets/SQLite DBs.
