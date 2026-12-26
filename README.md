# ForensIQ India

ForensIQ India is an educational, explainable financial anomaly screening and investigation prototype for historical standalone annual financial statements of Indian non-financial issuers. It prioritizes unusual financial patterns for **human review** using frozen, versioned statistical scoring, approved supporting machine learning diagnostics, structured evidence provenance, and a single-user local investigation workspace.

ForensIQ is **not** a fraud detector, credit-rating engine, default predictor, or automated decision system. All core phases—research baseline (`feasibility/`, through Phase 0C.3), analytical engine (`analytics/`, Phases 1A–1D), FastAPI backend (`backend/`, Phases 2A–2C), and React frontend (`frontend/`, Phases 3A–3B)—are complete and validated on branch `phase-1`.

## 1. The Financial Problem & Analytical Distinctions

Reviewing hundreds of multi-year corporate financial statements manually is slow and inconsistent, yet black-box anomaly scores fail to distinguish benign business events (acquisitions, small-base growth, working-capital cycles) from accounting or data-quality issues. ForensIQ addresses this by combining transparent statistical prioritization with explicit eligibility gates and source provenance.

Always keep five distinctions in mind when interpreting outputs:

- **Financial anomaly screening vs. fraud detection:** Elevated empirical tail scores measure statistical rarity relative to historical peers, **not** fraud, misconduct, or default probability.
- **Synthetic evaluation vs. real-world accuracy:** Archived benchmark metrics (`AP`, `ROC-AUC`, `Recall@K`) evaluate synthetic anomaly injections from Phase 0C.2—not real-world fraud detection accuracy. No confirmed fraud labels were used.
- **Conditional cash yield estimation vs. future cash forecasting:** RidgePlus estimates expected same-year operating cash flow yield conditioned on contemporaneous predictors (`sales_growth`, `asset_growth`, `net_margin`, `asset_turnover`); it is **not** a future cash flow forecast.
- **Dataset provenance vs. independently verified evidence:** Of `15,862` evidence links across the panel, `15,358` are dataset extractions with no linked source document (`no_source_document_linked`), and `504` carry document/filing links (`local_pdf_archived`, `archived_pdf_sha256`, `online_filing_read_no_binary`, `online_or_indexed_extract`, `unavailable_blocked`, `url_linked_no_local_binary`).
- **Retrospective analysis vs. point-in-time analysis:** Screening uses restated/archived annual report snapshots without point-in-time filing-date availability.

## 2. Dataset, Populations & Data-Quality Challenges

The application panel covers standalone annual statements (FY2018–FY2026) adapted from the pinned PhdSatyam/Phddata snapshot, with versioned corrections (`14` total: `10` from Phase `0A.1`, `2` from `PAT_v1`, and `2` from `C3_TR_v1`):

| Population | Count | Role |
|---|---:|---|
| Extended dataset | `1,082` obs / `335` companies | Full analytical panel |
| Provisional core-eligible | `1,029` obs / `325` companies | Passes core data-quality gates |
| Frozen reference (FY2018–FY2022) | `412` obs | Reference-only; never ranked |
| Scored validation (FY2023) | `126` obs | Primary ranked investigation candidates |
| Scored historical test (FY2024–FY2026) | `491` obs | Primary ranked investigation candidates |
| **Total primary ranked queue** | **`617` obs** | Ranked by empirical directional tail |
| Quality-withheld (separate queue) | `53` obs | Unranked (`anomaly_rank = null`) |
| Industry-supported vs. pooled fallback | `353` / `264` | Minimum reference support: 25 obs & 8 companies |

Key data-quality challenges explicitly handled by eligibility gates rather than hidden imputation:

- **Edition conflicts & reporting scope:** Conflicting filing vintages withhold affected observations into the separate 53-row Quality Review queue.
- **Unavailable vs. zero:** Missing/non-finite ratios remain `null` (`Unavailable` in the UI)—never silently encoded as `0`.
- **Working-capital evidence gates:** Specialized screening stays tightly restricted (`9` receivables gap eligible, `12` inventory gap eligible, `6` both, `5` both & core-eligible). Versioned overrides do not automatically unlock specialized screening (e.g., Astra Microwave `C3_TR_v1` holds).

## 3. Analytical Engine & Model Roles

1. **Primary Ranking — Five-Feature Directional Empirical Tail (`analytics/statistics/`):**
   - Evaluates `sales_growth`, `net_margin`, `asset_growth`, `ocf_assets`, and `accruals` against the frozen FY2018–FY2022 standalone reference (`phase_1b_core_standalone_FY2018_2022`).
   - Preserves exact tie groups (`186` unique `Tail` scores, `561` tied rows; top-5 share `0.9976`). Filtering never rewrites global rank (`filtered_position` is displayed separately).
   - Supporting diagnostics include directional Z-scores, modified Z-scores (MAD), IQR deviations, and past-only historical deterioration indicators.
2. **Supporting ML — Signed Isolation Forest (`IF_signed`):**
   - Independent multivariate anomaly diagnostic across all `617` scored observations (`agreement_20`: `both=11`, `statistical_only=9`, `isolation_only=9`, `neither=588`).
   - Provides non-causal median-replacement sensitivity context. It **never** modifies or breaks ties in the primary Tail queue.
3. **Supporting ML — RidgePlus Cash Flow Yield (`RidgePlus_cash`):**
   - Estimates conditional operating cash flow yield (`ocf_assets`) alongside a median cash baseline.
   - `601` scored observations sit within training predictor support and receive expected yield, residual, and weak-cash rank.
   - `16` out-of-support observations withhold operational predictions (`null`) rather than extrapolating silently.
4. **Explainability, Evidence & Historical Cases (`analytics/explanations/`):**
   - Generates `2,934` structured financial alert records across `662` distinct observations and `295` companies (`609 / 617` scored observations have at least one alert), `5,123` suggested investigation questions, `15,862` provenance/evidence links, and `27` archived historical case records (`22` inside the panel, `5` outside).
5. **Single-User Investigation Workspace (`backend/app/investigations/`):**
   - Stores analyst-authored review status (`open`, `in_review`, `closed`), dispositions (`unusual_financial_behaviour`, `explained_exceptional_event`, `data_quality_or_scope_issue`, `further_investigation_required`, `inconclusive`), plain-text notes, and transactional activity logs in local SQLite (`.local-data/app/investigations.sqlite3`). User state never alters immutable DuckDB analytical rankings.

## 4. Actual Evaluation Results

### Archived Synthetic Anomaly Benchmark (`time` / `F0` / `test`, `n = 519`, Phase 0C.2)
*Evaluates synthetic injections only—not real-world fraud detection accuracy.*

| Model | Family | AP | ROC-AUC | Recall@10 | Recall@20 | Recall@50 |
|---|---|---:|---:|---:|---:|---:|
| `Tail` (primary) | Statistical | `0.2324` | `0.7126` | `0.0447` | `0.0880` | `0.1706` |
| `Zmean` | Statistical | `0.2290` | `0.7044` | `0.0352` | `0.0816` | `0.1920` |
| `MAD` | Statistical | `0.2182` | `0.7039` | `0.0388` | `0.0721` | `0.1932` |
| `IF_signed` (supporting) | ML | `0.2070` | `0.6768` | `0.0339` | `0.0764` | `0.1663` |
| `IF_log` | ML | `0.2007` | `0.6703` | `0.0323` | `0.0733` | `0.1666` |
| `Huber_cash` | Regression | `0.1963` | `0.6288` | `0.0438` | `0.0788` | `0.1653` |

### Retrospective In-Support Cash Yield Evaluation (`RidgePlus_cash` vs. `Median_cash`)

| Partition | Observations | Model | MAE | RMSE | R² |
|---|---:|---|---:|---:|---:|
| Validation (`FY2023`) | `124` | `RidgePlus_cash` | `0.0514` | `0.0690` | `0.2531` |
| Validation (`FY2023`) | `124` | `Median_cash` | `0.0586` | `0.0799` | `-0.0005` |
| Historical test (`FY2024–FY2026`) | `477` | `RidgePlus_cash` | `0.0519` | `0.0748` | `0.2155` |
| Historical test (`FY2024–FY2026`) | `477` | `Median_cash` | `0.0591` | `0.0845` | `-0.0001` |

## 5. System Architecture & Technology Stack

```text
ForensIQ/
├── analytics/      # Offline Python engine (Phases 1A–1D): DuckDB, NumPy, Pandas, SciPy, scikit-learn, Joblib
├── backend/        # FastAPI modular monolith (Phases 2A–2C): 34 OpenAPI paths / 39 ops, read-only DuckDB + SQLite v1
├── frontend/       # React 19 + Vite 6 + Tailwind v4 + React Router 7 + Plotly (basic) + Lucide (6 pages, 3 charts)
├── feasibility/    # Immutable historical research baseline through Phase 0C.3
├── tests/          # 80 Python unit/integration tests (analytical engine + FastAPI + SQLite)
├── start_forensiq.ps1  # Windows local launcher (prerequisites check, no auto-install/rebuild/retrain)
└── .local-data/    # Git-ignored private inputs, regenerated Parquet/Joblib outputs, and SQLite workspace
```

## 6. Local Setup, Startup & Verification

Prerequisites: Python `3.13.x` virtual environment at `.venv\`, Node.js `22.x` / npm `10.x`, and authorized local inputs restored under `.local-data/` (see [RESTORE.md](RESTORE.md)).

```powershell
# Quick one-command local launch (validates prerequisites, serves built frontend/dist + FastAPI on localhost):
.\start_forensiq.ps1
# Or check prerequisites only / use Vite dev server:
.\start_forensiq.ps1 -CheckOnly
.\start_forensiq.ps1 -Dev
```

Manual startup (if preferred):

```powershell
# Terminal 1 — FastAPI backend (http://127.0.0.1:8000, OpenAPI at /docs):
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
# Terminal 2 — Frontend (http://127.0.0.1:5173):
cd frontend
npm install          # first time only
npm run build        # build production assets into frontend/dist
npm run preview      # serve built frontend (or 'npm run dev' for development)
```

Copy `frontend/.env.example` to `frontend/.env.local` if you need to customize `VITE_API_BASE_URL`. Optional backend environment variables: `FORENSIQ_ROOT`, `FORENSIQ_SQLITE_PATH`, `FORENSIQ_CORS_ORIGINS`.

### Testing & Reproducibility

```powershell
# Validate existing Phase 1A–1D outputs & Phase 1D SHA-256 manifest without rebuilding:
.\.venv\Scripts\python.exe -B -m analytics.pipeline --validate-only
# Rebuild the complete analytical pipeline (1A -> 1B -> 1C.1 -> 1C.2 -> 1D):
.\.venv\Scripts\python.exe -B -m analytics.pipeline --stages all
# Complete Python regression suite (80 tests: analytical + backend + SQLite):
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
# Frontend tests & production build:
cd frontend; npm test; npm run build
```

Phase 4 independently rebuilt `analytics.pipeline --stages all` against an isolated copy of `.local-data/` inputs in `156.59s`: all **75 / 75** output files across Phases 1A–1D matched the frozen baseline **byte-for-byte on SHA-256**.

## 7. Demonstration Workflow

*The examples below illustrate ForensIQ's analytical explanations and data-quality safeguards. None of these companies are claimed to have committed fraud.*

1. **Unusual asset growth & RidgePlus withholding — `E2E FY2025` (`/anomalies/E2E_2025`):** Ranked `#2` (tie group of 5 starting `#1`, `Tail = 0.9976`, `IF_rank = 19`, `agreement_20 = both`) with `asset_growth = 911.1%` and `sales_growth = 73.6%`. Compared against a **pooled fallback** reference (not industry-specific). RidgePlus cash expectation is **withheld** (`null`) because `asset_growth` lies outside the training predictor support envelope.
2. **Weak cash flow vs. conditional expectation — `MANORAMA FY2024` (`/anomalies/MANORAMA_2024`):** Ranked `#4` (tie group of 5 starting `#1`, `Tail = 0.9976`, `IF_rank = 2`, `agreement_20 = both`, **industry-supported**). Reported `ocf_assets = -20.8%` vs. conditional RidgePlus expectation `8.2%` (residual `-29.0 pp`, weak-cash rank `#1`; median baseline `10.5%`).
3. **Data-quality withholding — `ITC FY2025` (`/data-quality`):** Held in the separate unranked Quality Review queue (`core_quality_gate`, `edition_conflict`) with a versioned `PAT_v1` correction and linked NSE annual report URL—never assigned an anomaly rank.
4. **Corrected input with held specialized gate — `Astra Microwave` (`/data-quality`):** `C3_TR_v1` corrects FY2025 `trade_receivables` (`0.00 -> 782.76` INR cr, AR p.172) and FY2026 (`6.51 -> 686.92` INR cr, BM outcome p.8), yet `tr_gap` stays held (`c3_trade_hold = true`)—illustrating that a corrected value is not automatically eligible for specialized working-capital screening.

## 8. Data Attribution, Redactions & Restrictions

Financial statement data is adapted from PhdSatyam's [NSE annual report data, pinned snapshot](https://github.com/PhdSatyam/Phddata/tree/51a6909436220536e7aedf91bcf1d3624b80776c). The upstream [license](https://github.com/PhdSatyam/Phddata/blob/51a6909436220536e7aedf91bcf1d3624b80776c/LICENSE) identifies extracted data as [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and upstream site code as MIT. ForensIQ filtered and normalized financial records, investigated source discrepancies, applied versioned corrections, calculated ratios and experimental statistics, and prepared SQL profiling outputs. Preserve the creator credit, source and license link and identify changes when sharing the adapted data. The upstream data license does not grant a license to the ForensIQ project code. A code license has not yet been selected by the project owner.

NSE exchange metadata and underlying issuer reports have separate rights. Redistribution permission for the exchange-derived inputs has not been established. The complete exchange crosswalk and original issuer-level industry assignments were withheld from this publication copy. Ordinary financial values, computed ratios, saved aggregate results and historical evidence references are retained. Source inputs and archived full versions stay in private local storage. See [NSE Data Sharing & Usage Policy](https://www.nseindia.com/static/market-data/nse-data-policy).

The [publication redaction manifest](PUBLICATION_REDACTIONS.csv) identifies each modified historical file by original and public SHA-256. Blanked industry values in the public extracts are deliberate omissions. See [RESTORE.md](RESTORE.md) for authorized local restoration. Private datasets, generated Parquet/Joblib/SQLite files, source PDFs, `node_modules/`, `frontend/dist/`, and `.env.local` are excluded from Git.

## 9. Known Limitations & Future Public Hosting Requirements

**Current prototype limitations:**
- Local single-user application with **no authentication, RBAC, or multi-user collaboration**. Bind to `127.0.0.1` only.
- Retrospective panel (no filing-date point-in-time guarantee), `264` pooled fallback rows, `16` withheld RidgePlus predictions, `15,358 / 15,862` evidence links without an attached filing document, and non-causal IF median-replacement diagnostics.
- Harmless build/test warnings: Vite chunk-size notice for bundled `plotly.js-basic-dist-min` (~493 kB gzip) and Starlette `TestClient` deprecation notice recommending `httpx2`.

**Requirements for any future public hosted deployment (not implemented in this prototype):**
- Authentication, authorization/RBAC, per-user or workspace-scoped investigation storage, and CSRF protection.
- HTTPS termination via reverse proxy, hardened CORS origins, rate limiting, and structured audit logging.
- Verified legal redistribution clearance for exchange-derived metadata and underlying issuer PDFs before serving them publicly.
- Managed database backups, migration tooling, secrets management, and containerized/CI deployment checks.

See [analytics/README.md](analytics/README.md), [analytics/CHECKPOINT.md](analytics/CHECKPOINT.md), [backend/README.md](backend/README.md), and [HANDOFF.md](HANDOFF.md) for implementation details.
