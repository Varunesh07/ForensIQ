# Proposed architecture • no implementation in this phase

## System and data flow

```mermaid
flowchart LR
 A[Immutable local snapshots and filing PDFs] --> B[Python offline validation]
 B --> C[Versioned fields and reviewed overrides]
 C --> D[Financial features and quality gates]
 D --> E[Historical references and batch scoring]
 E --> F[Read-only Parquet release]
 F --> G[DuckDB queries inside FastAPI]
 G --> H[React client]
 H --> G
 G <--> I[SQLite notes and case state]
 G --> J[Evidence index and local file resolver]
```

Run the batch separately from one Python web process. Use React with Vite, TypeScript, Tailwind and Plotly.js for exploration, linked financial charts and annotated gaps. No server rendering is needed for a local analyst. Serve the built client and FastAPI from one origin. Pydantic validates requests, versioned responses and enum values. DuckDB reads Parquet directly for filters and medians. Use SQLite for low-volume editable state. PostgreSQL becomes relevant only with concurrent writers. No external service, job broker, distributed infrastructure or live inference is needed. A local loopback demo is the target. Public or multi-user access requires a separate security design.

## Transition and release pipeline

1. Keep feasibility snapshots read-only. Extract field mapping, identity checks, units and provenance from 0A.1 into pure functions with explicit inputs. Match symbol through a dated identity table using exchange and ISIN where available. Never merge solely on a company name.
2. Validate fiscal end, currency, precision and statement basis. Store original and comparative editions separately. Preserve reported decimal amounts and declared unit before converting to INR crore. A missing or ambiguous unit blocks the cell. Reviewed overrides point to prior cells and evidence. Reject duplicates and cyclic correction chains.
3. Port 0C.1 formula masks and 0C.3 maturity and scope checks. Require fiscal adjacency for lagged features. Preserve missing reasons and input lineage. Derive provisional and cleared views separately. Emit coverage and exception reconciliations before fitting.
4. Extract functions from 0C.2 models.py into explicit training, transform, score and explain modules. Eliminate script imports with file-writing side effects. Freeze train IDs, validation folds, transform parameters, peer support, seed, feature order, library versions, coefficient vectors and model settings. Check prior-only history and isolate grouped tests. A correction to training data creates a new fitted version. A held-out correction permits a clearly marked fixed-model comparison.
5. Precompute components, ranks, residuals, source flags, uncertainty notes and explanation references. Prefer validated numeric parameters and precomputed results to loading serialized models. If a forest must be replayed, load only trusted, locally produced artifacts with verified hashes and matching environment. Never accept uploaded executable models.
6. Write to a staging release and verify checksums, row counts, key joins, score comparability and golden examples. Promote the release pointer only after passing tests. Keep the prior release readable. Incomplete releases remain unpublished. Pin each analyst view and case to a release. A revision generates a comparison prompt, never an in-place financial edit.

## Proposed contracts

Immutable analytical records use versioned Parquet tables. IDs are stable opaque strings unless a composite key is specified. Missing financial numbers are nullable decimals with a reason. Ratios are fractions, dates are ISO dates and times are UTC. Never serialize NaN or infinity.

| Entity | Key and relationships | Constraint |
|---|---|---|
| Release | release_id, parent, manifest digest, as-of date | Immutable after validation |
| Industry | industry_id, taxonomy version, name | Dated membership separate from company identity |
| Company | company_id, legal name, dated exchange symbol and ISIN | Reject overlapping symbol mappings |
| Observation | obs_id, release, company, industry, fiscal close, basis, vintage | Unique company/close/basis/vintage in a release |
| Source document | doc_id, publisher, URL, dates, hash or absence reason, stored path | Record publication and availability separately |
| Raw financial field | cell_id, obs_id, field code, printed amount, unit, normalized amount, document and page | Preserve asset bucket, subtotal and original edition |
| Correction | correction_id, prior cell, replacement, evidence, reason, reviewer, date | Append only, one approved successor per release |
| Feature definition | feature_id and version, inputs, formula, gates, display unit | Immutable semantics |
| Feature value | obs_id and definition version, value, status, input cell links | Every lag points to its actual financial period |
| Quality decision | decision_id, rule version, cell or feature, severity, rationale | Trace exclusions as well as approvals |
| Model version | model_id, train digest, configuration, feature versions, seed and artifact hashes | Tied to reproducible input snapshot |
| Score | obs_id, model_id, cohort, score, components, references and support | Rank unique by cohort and stable tie order |
| Alert | alert_id, obs_id, category, linked scores or rule, evidence status | Multiple categories permitted without duplicate queue slots |

Editable SQLite state holds investigation_id, pinned release and obs_id, status, disposition, revision and timestamps. Investigation-alert links permit several questions. Notes use note_id, investigation_id, text, timestamp, author and optional superseded note. Watchlists use list_id, owner and label, with unique list/company membership. Enforce foreign keys within SQLite and validate external release references on write. Use transactions and revision checks. Do not delete a release still referenced by a case.

## HTTP boundary

All routes under /api/v1. Reads accept release_id. Fiscal filters use fy_end_year and basis=standalone. Responses include release, units, filters, support, quality flags and missing reasons. Lists use bounded limit and cursor. Sort deterministically. API handlers query frozen records or write analyst state, never fit models.

| Method and route | Inputs and response |
|---|---|
| GET /overview | Year, industry. Return eligible counts, trends and hold counts |
| GET /companies | q, industry and year. Return IDs and dated symbol matches |
| GET /companies/{id}/history | Start and end year. Return statements and explicit gaps |
| GET /observations/{id}/ratios | Feature or category. Return values, formulas, inputs and flags |
| GET /observations/{id}/peers | Feature and period. Return support, reference quantiles and fallback |
| GET /alerts | Year, category, industry, budget and status. Return cohort, tied ranks and queue slots |
| GET /alerts/{id}/explanation | Return method version, signed components, actual and fitted values and questions |
| GET /evidence/{id} | Optional page. Return verified metadata, allowed local page or absence reason |
| GET /quality | Observation, severity, field. Return rule decisions and corrections |
| GET or POST /investigations | Filter by status or open a pinned case with alert IDs |
| PATCH /investigations/{id} | Revision, transition, reason. Return new state or conflict |
| GET or POST /investigations/{id}/notes | Read timeline or append validated plain text |
| GET or POST /watchlists | List or create a local list |
| PUT or DELETE /watchlists/{id}/companies/{company} | Manage membership without changing observations |
| GET /research | Panel, split, model and scenario. Return frozen metrics, sample size and limitations |

An absent optional value returns 200 with null and reason. Use 404 for unknown IDs, 409 for stale edits or conflicting versions, 422 for invalid periods, transitions or unsupported budgets and 503 when no valid release exists. Return a stable error code and recovery instruction without raw filesystem or stack details. A missing PDF must not block the financial view. Resolve evidence from allowlisted document IDs, validate the local path and hash, never fetch arbitrary client URLs. Restrict third-party redistribution and keep source availability visible.

## Verification and delivery

Keep unittest for numeric golden cases and import checks. Add FastAPI contract tests and a browser smoke test in later phases. Verify offline replay, missing-source behavior, review persistence and correction history. Package a local demo first. Optional Docker can pin dependencies and mount read-only releases separately from editable local state.
