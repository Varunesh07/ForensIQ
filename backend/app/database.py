"""Safe per-request DuckDB read-only Parquet access and startup validation."""
from __future__ import annotations

import json
import math
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

import duckdb

from .config import (
    ANALYTICAL_TABLES,
    EXPECTED_SNAPSHOT_COUNTS,
    EXTRA_ANALYTICAL_CSVS,
    EXTRA_ANALYTICAL_TABLES,
    REPO_RESEARCH_CSVS,
    REQUIRED_MANIFESTS,
    Settings,
)
from .schemas import sanitize_value

REPO_ROOT = Path(__file__).resolve().parents[2]
_ALL_PARQUET_TABLES = {**ANALYTICAL_TABLES, **EXTRA_ANALYTICAL_TABLES}


@dataclass(frozen=True)
class ReadinessState:
    ready: bool
    dataset_version: str | None = None
    reference_id: str | None = None
    scoring_version: str | None = None
    model_version: str | None = None
    explanation_rule_version: str | None = None
    available_fiscal_years: tuple[int, ...] = ()
    populations: dict[str, int] = field(default_factory=dict)
    checked_tables: int = 0
    issues: tuple[str, ...] = ()


def _resolved_table_path(data_root: Path, view_name: str) -> Path:
    if view_name not in _ALL_PARQUET_TABLES:
        raise ValueError(f"Unregistered analytical view: {view_name}")
    spec = _ALL_PARQUET_TABLES[view_name]
    root_resolved = data_root.resolve()
    target = (root_resolved / spec.relative_path).resolve()
    if not target.is_relative_to(root_resolved):
        raise ValueError(f"Analytical path escapes configured root for view '{view_name}'")
    return target


def _resolved_csv_path(data_root: Path, csv_name: str) -> Path:
    if csv_name in EXTRA_ANALYTICAL_CSVS:
        base = data_root.resolve()
        rel = EXTRA_ANALYTICAL_CSVS[csv_name]
    elif csv_name in REPO_RESEARCH_CSVS:
        base = REPO_ROOT.resolve()
        rel = REPO_RESEARCH_CSVS[csv_name]
    else:
        raise ValueError(f"Unregistered analytical CSV: {csv_name}")
    target = (base / rel).resolve()
    if not target.is_relative_to(base):
        raise ValueError(f"CSV path escapes allowed root for '{csv_name}'")
    return target


def _sql_quote_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


@contextmanager
def open_readonly_views(
    data_root: Path,
    view_names: tuple[str, ...],
    csv_names: tuple[str, ...] = (),
) -> Iterator[duckdb.DuckDBPyConnection]:
    """Open a fresh in-memory DuckDB connection with allowlisted read-only Parquet/CSV views.

    Using a short-lived connection per request avoids sharing mutable DuckDB state
    across concurrent FastAPI worker threads while keeping startup and query overhead low.
    """
    db = duckdb.connect(database=":memory:")
    try:
        for view_name in view_names:
            path = _resolved_table_path(data_root, view_name)
            if not path.is_file():
                raise FileNotFoundError(f"Missing required analytical table '{view_name}'")
            quoted = _sql_quote_literal(path.as_posix())
            db.execute(f"CREATE VIEW {view_name} AS SELECT * FROM read_parquet({quoted})")
        for csv_name in csv_names:
            path = _resolved_csv_path(data_root, csv_name)
            if not path.is_file():
                raise FileNotFoundError(f"Missing required analytical CSV '{csv_name}'")
            quoted = _sql_quote_literal(path.as_posix())
            db.execute(
                f"CREATE VIEW {csv_name} AS SELECT * FROM read_csv({quoted}, header=true, delim=',', quote='\"', escape='\"', strict_mode=false)"
            )
        yield db
    finally:
        db.close()


def rows_to_dicts(cursor: duckdb.DuckDBPyConnection) -> list[dict[str, Any]]:
    """Fetch cursor results as JSON-safe dictionaries with non-finite floats mapped to None."""
    columns = [desc[0] for desc in cursor.description]
    raw_rows = cursor.fetchall()
    return [
        {col: sanitize_value(val) for col, val in zip(columns, row)}
        for row in raw_rows
    ]


def compute_total_pages(total_items: int, page_size: int) -> int:
    return math.ceil(total_items / page_size) if total_items > 0 else 0


def validate_analytical_data(settings: Settings) -> ReadinessState:
    """Validate manifests, versions, schemas, primary keys, and snapshot invariants via DuckDB SQL."""
    issues: list[str] = []
    root = settings.data_root.resolve()

    if not root.is_dir():
        return ReadinessState(ready=False, issues=("Configured private data root is unavailable.",))

    # 1. Manifest presence and status validation
    manifests: dict[str, dict[str, Any]] = {}
    for key, rel in REQUIRED_MANIFESTS.items():
        path = (root / rel).resolve()
        if not path.is_file():
            issues.append(f"Missing manifest '{key}' ({rel}).")
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            issues.append(f"Unreadable or invalid JSON in manifest '{key}'.")
            continue
        manifests[key] = data
        if key.endswith("_summary") and data.get("status") != "passed":
            issues.append(f"Upstream summary '{key}' has status '{data.get('status')}', expected 'passed'.")

    # 2. Cross-phase version compatibility
    dataset_version = None
    reference_id = None
    scoring_version = None
    model_version = None
    explanation_rule_version = None
    if len(manifests) == len(REQUIRED_MANIFESTS):
        s1b = manifests["phase_1b_summary"]
        s1c1 = manifests["phase_1c1_summary"]
        s1c2 = manifests["phase_1c2_summary"]
        s1d = manifests["phase_1d_summary"]
        m1d = manifests["phase_1d_manifest"]
        dataset_version = str(s1b.get("dataset_version", ""))
        reference_id = str(s1c1.get("reference_id", ""))
        scoring_version = str(s1c1.get("scoring_version", ""))
        model_version = str(s1c2.get("model_version", ""))
        explanation_rule_version = str(s1d.get("explanation_rule_version", ""))

        if s1c1.get("input_dataset_version") != dataset_version:
            issues.append("Dataset version mismatch between Phase 1B and Phase 1C.1.")
        if s1c2.get("dataset_version") != dataset_version:
            issues.append("Dataset version mismatch between Phase 1B and Phase 1C.2.")
        if s1d.get("dataset_version") != dataset_version or m1d.get("dataset_version") != dataset_version:
            issues.append("Dataset version mismatch between Phase 1B and Phase 1D.")
        if not (s1c2.get("reference_id") == reference_id and s1d.get("reference_id") == reference_id):
            issues.append("Reference ID mismatch across Phase 1C.1, 1C.2, and 1D.")
        if m1d.get("explanation_rule_version") != explanation_rule_version:
            issues.append("Explanation rule version mismatch between Phase 1D summary and manifest.")

    # 3. Table existence, required columns, and primary-key integrity via DuckDB
    checked_tables = 0
    existing_views: list[str] = []
    for view_name, spec in ANALYTICAL_TABLES.items():
        path = _resolved_table_path(root, view_name)
        if not path.is_file():
            issues.append(f"Missing analytical table '{view_name}' ({spec.relative_path}).")
            continue
        existing_views.append(view_name)

    populations: dict[str, int] = {}
    fiscal_years: tuple[int, ...] = ()
    if existing_views:
        db = duckdb.connect(database=":memory:")
        try:
            for view_name in existing_views:
                spec = ANALYTICAL_TABLES[view_name]
                quoted = _sql_quote_literal(_resolved_table_path(root, view_name).as_posix())
                db.execute(f"CREATE VIEW {view_name} AS SELECT * FROM read_parquet({quoted})")
                col_rows = db.execute(f"DESCRIBE {view_name}").fetchall()
                actual_cols = {str(r[0]) for r in col_rows}
                missing_cols = sorted(set(spec.required_columns) - actual_cols)
                if missing_cols:
                    issues.append(f"Table '{view_name}' missing required column(s): {', '.join(missing_cols)}.")
                    continue

                pk_cols = list(spec.primary_key)
                null_cond = " OR ".join(f'"{c}" IS NULL' for c in pk_cols)
                null_count = int(db.execute(f"SELECT COUNT(*) FROM {view_name} WHERE {null_cond}").fetchall()[0][0])
                if null_count > 0:
                    issues.append(f"Table '{view_name}' contains {null_count} NULL primary key value(s).")
                if len(pk_cols) == 1:
                    col = pk_cols[0]
                    dup_check = db.execute(
                        f'SELECT COUNT(*) - COUNT(DISTINCT "{col}") FROM {view_name}'
                    ).fetchall()[0][0]
                else:
                    cols_sql = ", ".join(f'"{c}"' for c in pk_cols)
                    dup_check = db.execute(
                        f"SELECT COUNT(*) - (SELECT COUNT(*) FROM (SELECT DISTINCT {cols_sql} FROM {view_name})) FROM {view_name}"
                    ).fetchall()[0][0]
                if int(dup_check) > 0:
                    issues.append(f"Table '{view_name}' contains {int(dup_check)} duplicate primary key row(s).")
                checked_tables += 1

            # 4. Baseline snapshot counts (only if key views loaded cleanly)
            needed = {
                "observation_summary",
                "isolation_forest_scores",
                "ridge_cash_predictions",
                "historical_case_investigations",
            }
            if needed.issubset(existing_views) and not any("missing required column" in msg for msg in issues):
                summary_row = db.execute(
                    """
                    SELECT
                        COUNT(*),
                        COUNT(DISTINCT symbol),
                        SUM(CASE WHEN core_eligible THEN 1 ELSE 0 END),
                        SUM(CASE WHEN population_status = 'reference_only' THEN 1 ELSE 0 END),
                        SUM(CASE WHEN population_status = 'scored_candidate' THEN 1 ELSE 0 END),
                        SUM(CASE WHEN population_status = 'quality_withheld' THEN 1 ELSE 0 END),
                        SUM(CASE WHEN receivables_gap_eligible THEN 1 ELSE 0 END),
                        SUM(CASE WHEN inventory_gap_eligible THEN 1 ELSE 0 END),
                        SUM(CASE WHEN both_working_capital_gaps_eligible THEN 1 ELSE 0 END),
                        SUM(CASE WHEN both_working_capital_gaps_eligible AND core_eligible THEN 1 ELSE 0 END)
                    FROM observation_summary
                    """
                ).fetchall()[0]
                if_count = int(db.execute("SELECT COUNT(*) FROM isolation_forest_scores").fetchall()[0][0])
                ridge_row = db.execute(
                    """
                    SELECT
                        SUM(CASE WHEN ridge_prediction_eligible THEN 1 ELSE 0 END),
                        SUM(CASE WHEN NOT ridge_prediction_eligible THEN 1 ELSE 0 END)
                    FROM ridge_cash_predictions
                    """
                ).fetchall()[0]
                case_count = int(db.execute("SELECT COUNT(*) FROM historical_case_investigations").fetchall()[0][0])

                populations = {
                    "extended_observations": int(summary_row[0] or 0),
                    "companies": int(summary_row[1] or 0),
                    "core_eligible_observations": int(summary_row[2] or 0),
                    "reference_only_observations": int(summary_row[3] or 0),
                    "scored_observations": int(summary_row[4] or 0),
                    "quality_withheld_observations": int(summary_row[5] or 0),
                    "isolation_forest_scores": if_count,
                    "ridge_supported_predictions": int(ridge_row[0] or 0),
                    "ridge_unsupported_predictions": int(ridge_row[1] or 0),
                    "receivables_gap_eligible": int(summary_row[6] or 0),
                    "inventory_gap_eligible": int(summary_row[7] or 0),
                    "both_wc_gaps_eligible": int(summary_row[8] or 0),
                    "both_wc_gaps_core_eligible": int(summary_row[9] or 0),
                    "historical_case_investigations": case_count,
                }
                if settings.enforce_snapshot_invariants:
                    for metric, expected in EXPECTED_SNAPSHOT_COUNTS.items():
                        actual = populations.get(metric)
                        if actual != expected:
                            issues.append(
                                f"Snapshot invariant mismatch for '{metric}': expected {expected}, found {actual}."
                            )

                fy_rows = db.execute(
                    "SELECT DISTINCT CAST(fy_end_year AS INTEGER) FROM observation_summary ORDER BY 1"
                ).fetchall()
                fiscal_years = tuple(int(r[0]) for r in fy_rows)
        finally:
            db.close()

    return ReadinessState(
        ready=len(issues) == 0,
        dataset_version=dataset_version,
        reference_id=reference_id,
        scoring_version=scoring_version,
        model_version=model_version,
        explanation_rule_version=explanation_rule_version,
        available_fiscal_years=fiscal_years,
        populations=populations,
        checked_tables=checked_tables,
        issues=tuple(issues),
    )
