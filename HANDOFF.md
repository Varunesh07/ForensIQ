# ForensIQ India — final handoff

## Current state

ForensIQ India is complete on branch `phase-1` in `D:\ForensIQ`. All phases—historical feasibility research (`feasibility/`, through Phase 0C.3), offline analytical engine (`analytics/`, Phases 1A–1D), FastAPI + DuckDB + SQLite backend (`backend/`, Phases 2A–2C), React/Vite/Tailwind frontend (`frontend/`, Phases 3A–3B), and final integration/reproducibility validation (**Phase 4**)—have been implemented and validated.

- **Analytical engine (Phases 1A–1D):** `analytics/` — DuckDB data foundation, feature registry (`26` implemented core/extended features), frozen-reference empirical directional tail scoring (`FY2018–22` reference), supporting signed Isolation Forest (`IF_signed`) and RidgePlus cash yield (`RidgePlus_cash`), structured explainability/provenance, and unified orchestrator (`analytics/pipeline.py`). Phase 1D commit: `a3d36e3`.
- **Backend (Phases 2A–2C):** `backend/` — FastAPI modular monolith with read-only DuckDB Parquet/CSV access, single-user SQLite investigation workspace (`.local-data/app/investigations.sqlite3`, schema v1), CORS allowing `GET/POST/PATCH/DELETE/OPTIONS` on explicit local origins, and **34 OpenAPI paths / 39 operations** under `/api/v1`. Commits: `6598524` (2A), `a94b01d` (2B), `3515423` (2C).
- **Frontend (Phases 3A–3B + Phase 4 fix):** `frontend/` — React 19 + Vite 6 + Tailwind CSS v4 + React Router 7 + Plotly (`plotly.js-basic-dist-min`) + Lucide. All **6 pages** complete (`Overview`, `Companies`, `Anomalies`, `Data Quality`, `Investigations`, `Research`), with **3 chart components** and URL-synced review budget (`/anomalies?budget=5` hydrates immediately; invalid values like `?budget=999` fall back safely to all 617). Commits: `7907159` (3A), `5afbf7e` (3B).
- **Local launcher (Phase 4):** `start_forensiq.ps1` validates prerequisites and launches FastAPI (`127.0.0.1:8000`) plus built `frontend/dist` (`127.0.0.1:5173`; `-Dev` for Vite dev server, `-CheckOnly` for prerequisite checks).

## Verified Phase 4 release validation

- **Full isolated pipeline rebuild:** `analytics.pipeline --stages all` against an isolated copy of `.local-data/` inputs completed in **`156.59s`** with **75 / 75** files matching the baseline **byte-for-byte on SHA-256** (including Phase 1A–1D outputs and trained `.joblib` artifacts). Temp copy deleted afterward.
- **Automated regression suites:**
  - Python (`.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v`): **80 / 80 PASS** (`164.33s`), including CORS preflight checks for `POST`, `PATCH`, and `DELETE`.
  - Frontend (`cd frontend; npm test`): **5 / 5 PASS** (including `parseBudgetParam` regression test).
  - Production build (`cd frontend; npm run build`): **PASS** (`11.67s`, harmless Plotly chunk-size warning ~493 kB gzip).
- **Production-build browser validation (`frontend/dist` + live FastAPI + isolated temp SQLite):** All 11 checks passed with **0 console errors** and **0 failed HTTP ≥ 400 requests**: Overview, `/anomalies?budget=5`, `/anomalies?budget=999`, direct reload of `/anomalies/E2E_2025` (withheld RidgePlus) and `/companies/E2E`, `MANORAMA_2024` (supported RidgePlus rank `#1`), Data Quality (`53` unranked, `14` corrections incl. `ITC_2025` and Astra `C3_TR_v1`), Research (`27` historical cases + synthetic disclaimer), full investigation lifecycle (`create → note → in_review → explained_exceptional_event → closed → reload persistence → list → unchanged top-5`), and `390×844` mobile layout.
- **Data protection audit:** `492` tracked files inspected prior to Phase 4 commit — `0` hits for Parquet, Joblib, pickle, PDF, SQLite, `.local-data/`, `node_modules/`, `dist/`, `.env.local`, or private crosswalks. Only `frontend/.env.example` is tracked under `frontend/.env*`.

## Local commands

```powershell
# Launch full app locally (serves built frontend/dist + FastAPI):
.\start_forensiq.ps1
# Prerequisite check / dev mode:
.\start_forensiq.ps1 -CheckOnly
.\start_forensiq.ps1 -Dev
# Validate existing analytical outputs without rebuilding:
.\.venv\Scripts\python.exe -B -m analytics.pipeline --validate-only
# Tests & production build:
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
cd frontend; npm test; npm run build
```

## Remaining limitations & release status

- **Release target:** Local single-user educational investigation prototype (**ready for local use and demonstration**). **Not** ready for unauthenticated public internet hosting without adding auth/RBAC, HTTPS, reverse proxy hardening, rate limiting, managed DB backups, and cleared redistribution rights for exchange-derived metadata.
- **Analytical restrictions:** Retrospective snapshot screening (not point-in-time), synthetic benchmarks are not real-world fraud accuracy, `264` pooled fallback rows are non-industry, `16` out-of-support RidgePlus estimates remain `null`, `15,358 / 15,862` provenance links lack attached filing PDFs, and Astra `C3_TR_v1` receivables overrides remain held outside `tr_gap`.
- **Harmless notices:** Bundled `plotly.js-basic-dist-min` Vite chunk warning (~493 kB gzip); Starlette `httpx2` deprecation warning in `TestClient`. No project code license has been selected yet by the repository owner.
