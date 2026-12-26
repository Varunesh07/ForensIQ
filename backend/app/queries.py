"""Reusable parameterized DuckDB query functions for Phase 2B consumption."""
from __future__ import annotations

from typing import Any

from .config import SUPPORTED_BASES, Settings
from .database import compute_total_pages, open_readonly_views, rows_to_dicts
from .errors import InvalidQueryError, ObservationNotFoundError
from .schemas import (
    CompanySummary,
    EvidenceLinkItem,
    ExplanationItem,
    HistoricalCaseItem,
    ObservationSummaryItem,
    PaginatedResult,
    PaginationMeta,
    PrimaryQueueItem,
    QualityReviewItem,
)

# Explicit allowlists for dynamic ORDER BY clauses (prevents SQL injection).
COMPANY_SORTS = {
    "symbol": "symbol",
    "company_name": "company_name",
    "observation_count": "observation_count",
    "best_rank": "best_rank",
    "last_fy": "last_fy",
}

QUEUE_SORTS = {
    "rank": "rank",
    "tail": '"Tail"',
    "fy_end_year": "fy_end_year",
    "symbol": "symbol",
    "if_rank": "if_rank",
    "ridge_weak_cash_rank": "ridge_weak_cash_rank",
    "alert_count": "alert_count",
}

QUALITY_SORTS = {
    "id": "id",
    "symbol": "symbol",
    "fy_end_year": "fy_end_year",
    "withholding_reason": "withholding_reason",
}

REVIEW_BUDGETS = (5, 10, 20, 50)

_OBS_SUMMARY_COLS = """
    id, symbol, company_name, CAST(fy_end_year AS INTEGER) AS fy_end_year, basis,
    partition, population_status, core_eligible, core_quality_status, withholding_reason,
    "Tail", CAST(rank AS INTEGER) AS rank,
    CAST(tie_start_rank AS INTEGER) AS tie_start_rank,
    CAST(tie_count AS INTEGER) AS tie_count,
    tie_group_id, primary_tail_drivers, peer_support_status, history_status,
    CAST(prior_consecutive AS INTEGER) AS prior_consecutive,
    if_anomaly_score, CAST(if_rank AS INTEGER) AS if_rank, if_top_20, agreement_20,
    ridge_prediction_eligible, ridge_expected_cash_yield, ridge_cash_residual,
    CAST(ridge_weak_cash_rank AS INTEGER) AS ridge_weak_cash_rank,
    ridge_eligibility_reason, median_cash_prediction,
    receivables_gap_eligible, inventory_gap_eligible, both_working_capital_gaps_eligible,
    TR_override, CAST(alert_count AS INTEGER) AS alert_count, alert_categories,
    CAST(explanation_count AS INTEGER) AS explanation_count,
    CAST(question_count AS INTEGER) AS question_count,
    CAST(evidence_link_count AS INTEGER) AS evidence_link_count,
    has_historical_case, historical_case_outcome,
    dataset_version, scoring_version, model_version, explanation_rule_version
"""

_QUEUE_COLS = """
    id, symbol, company_name, CAST(fy_end_year AS INTEGER) AS fy_end_year, basis,
    partition, "Tail", CAST(rank AS INTEGER) AS rank,
    CAST(tie_start_rank AS INTEGER) AS tie_start_rank,
    CAST(tie_count AS INTEGER) AS tie_count,
    tie_group_id, is_tied, top_5, top_10, top_20, top_50,
    primary_tail_drivers, headline_summary, tie_explanation,
    peer_support_status, history_status,
    if_anomaly_score, CAST(if_rank AS INTEGER) AS if_rank, if_top_20, agreement_20,
    ridge_prediction_eligible, actual_cash_yield, ridge_expected_cash_yield,
    ridge_cash_residual, CAST(ridge_weak_cash_rank AS INTEGER) AS ridge_weak_cash_rank,
    ridge_eligibility_reason, median_cash_prediction, cash_summary,
    receivables_gap_eligible, inventory_gap_eligible, both_working_capital_gaps_eligible,
    CAST(alert_count AS INTEGER) AS alert_count, alert_categories,
    CAST(question_count AS INTEGER) AS question_count,
    CAST(evidence_link_count AS INTEGER) AS evidence_link_count,
    has_historical_case, historical_case_outcome,
    dataset_version, explanation_rule_version
"""


def _validate_basis(basis: str) -> str:
    cleaned = basis.strip().lower()
    if cleaned not in SUPPORTED_BASES:
        raise InvalidQueryError(
            f"Unsupported reporting basis '{basis}'. Supported bases: {', '.join(SUPPORTED_BASES)}."
        )
    return cleaned


def _validate_pagination(page: int, page_size: int, max_page_size: int) -> tuple[int, int, int]:
    if page < 1:
        raise InvalidQueryError("Parameter 'page' must be >= 1.")
    if page_size < 1 or page_size > max_page_size:
        raise InvalidQueryError(f"Parameter 'page_size' must be between 1 and {max_page_size}.")
    return page, page_size, (page - 1) * page_size


def _validate_sort(sort_by: str, sort_dir: str, allowlist: dict[str, str]) -> tuple[str, str]:
    col = allowlist.get(sort_by)
    if col is None:
        raise InvalidQueryError(
            f"Invalid sort field '{sort_by}'. Allowed values: {', '.join(sorted(allowlist))}."
        )
    direction = sort_dir.strip().upper()
    if direction not in ("ASC", "DESC"):
        raise InvalidQueryError("Parameter 'sort_dir' must be 'asc' or 'desc'.")
    return col, direction


def get_dataset_summary(settings: Settings) -> dict[str, Any]:
    """Return concise application dataset summary directly from DuckDB."""
    with open_readonly_views(
        settings.data_root,
        ("observation_summary", "financial_alerts", "historical_case_investigations"),
    ) as db:
        row = db.execute(
            """
            SELECT
                COUNT(*) AS extended_observations,
                COUNT(DISTINCT symbol) AS companies,
                SUM(CASE WHEN core_eligible THEN 1 ELSE 0 END) AS core_eligible_observations,
                SUM(CASE WHEN population_status = 'reference_only' THEN 1 ELSE 0 END) AS reference_only_observations,
                SUM(CASE WHEN population_status = 'scored_candidate' THEN 1 ELSE 0 END) AS scored_observations,
                SUM(CASE WHEN population_status = 'quality_withheld' THEN 1 ELSE 0 END) AS quality_withheld_observations,
                SUM(CASE WHEN peer_support_status = 'industry_supported' THEN 1 ELSE 0 END) AS industry_supported_observations,
                SUM(CASE WHEN peer_support_status = 'pooled_fallback' THEN 1 ELSE 0 END) AS pooled_fallback_observations,
                MIN(CAST(fy_end_year AS INTEGER)) AS first_fy,
                MAX(CAST(fy_end_year AS INTEGER)) AS last_fy,
                MIN(dataset_version) AS dataset_version,
                MIN(explanation_rule_version) AS explanation_rule_version
            FROM observation_summary
            """
        ).fetchall()[0]
        alert_count = int(db.execute("SELECT COUNT(*) FROM financial_alerts").fetchall()[0][0])
        case_count = int(db.execute("SELECT COUNT(*) FROM historical_case_investigations").fetchall()[0][0])
        return {
            "extended_observations": int(row[0] or 0),
            "companies": int(row[1] or 0),
            "core_eligible_observations": int(row[2] or 0),
            "reference_only_observations": int(row[3] or 0),
            "scored_observations": int(row[4] or 0),
            "quality_withheld_observations": int(row[5] or 0),
            "industry_supported_observations": int(row[6] or 0),
            "pooled_fallback_observations": int(row[7] or 0),
            "first_fy": int(row[8]) if row[8] is not None else None,
            "last_fy": int(row[9]) if row[9] is not None else None,
            "financial_alerts": alert_count,
            "historical_cases": case_count,
            "dataset_version": str(row[10] or ""),
            "explanation_rule_version": str(row[11] or ""),
        }


def list_companies(
    settings: Settings,
    *,
    search: str | None = None,
    basis: str = "standalone",
    page: int = 1,
    page_size: int = 20,
    sort_by: str = "symbol",
    sort_dir: str = "asc",
) -> PaginatedResult[CompanySummary]:
    """List and search companies aggregated from observation_summary."""
    basis_val = _validate_basis(basis)
    page, page_size, offset = _validate_pagination(page, page_size, settings.max_page_size)
    order_col, order_dir = _validate_sort(sort_by, sort_dir, COMPANY_SORTS)

    where_clauses = ["basis = ?"]
    params: list[Any] = [basis_val]
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        where_clauses.append("(symbol ILIKE ? OR company_name ILIKE ?)")
        params.extend([pattern, pattern])
    where_sql = " AND ".join(where_clauses)

    base_cte = f"""
        WITH company_agg AS (
            SELECT
                symbol,
                MIN(company_name) AS company_name,
                basis,
                COUNT(*) AS observation_count,
                MIN(CAST(fy_end_year AS INTEGER)) AS first_fy,
                MAX(CAST(fy_end_year AS INTEGER)) AS last_fy,
                SUM(CASE WHEN population_status = 'scored_candidate' THEN 1 ELSE 0 END) AS scored_count,
                SUM(CASE WHEN population_status = 'quality_withheld' THEN 1 ELSE 0 END) AS quality_withheld_count,
                CAST(MIN(rank) AS INTEGER) AS best_rank,
                BOOL_OR(has_historical_case) AS has_historical_case,
                MIN(dataset_version) AS dataset_version
            FROM observation_summary
            WHERE {where_sql}
            GROUP BY symbol, basis
        )
    """
    with open_readonly_views(settings.data_root, ("observation_summary",)) as db:
        total = int(db.execute(f"{base_cte} SELECT COUNT(*) FROM company_agg", params).fetchall()[0][0])
        dv_row = db.execute("SELECT MIN(dataset_version) FROM observation_summary").fetchall()[0][0]
        cur = db.execute(
            f"""
            {base_cte}
            SELECT symbol, company_name, basis, observation_count, first_fy, last_fy,
                   scored_count, quality_withheld_count, best_rank, has_historical_case
            FROM company_agg
            ORDER BY {order_col} {order_dir} NULLS LAST, symbol ASC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        )
        items = [CompanySummary(**row) for row in rows_to_dicts(cur)]
    return PaginatedResult(
        items=items,
        pagination=PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=compute_total_pages(total, page_size),
        ),
        filters={"search": search or "", "basis": basis_val, "sort_by": sort_by, "sort_dir": order_dir.lower()},
        dataset_version=str(dv_row or ""),
    )


def get_observation_by_id(
    settings: Settings,
    observation_id: str,
    *,
    basis: str = "standalone",
) -> ObservationSummaryItem:
    """Look up a single observation by stable observation ID and reporting basis."""
    basis_val = _validate_basis(basis)
    obs_id = observation_id.strip()
    if not obs_id:
        raise InvalidQueryError("Observation ID must not be empty.")
    with open_readonly_views(settings.data_root, ("observation_summary",)) as db:
        cur = db.execute(
            f"SELECT {_OBS_SUMMARY_COLS} FROM observation_summary WHERE id = ? AND basis = ?",
            [obs_id, basis_val],
        )
        rows = rows_to_dicts(cur)
    if not rows:
        raise ObservationNotFoundError(f"Observation '{obs_id}' not found for basis '{basis_val}'.")
    return ObservationSummaryItem(**rows[0])


def get_company_history(
    settings: Settings,
    symbol: str,
    *,
    basis: str = "standalone",
) -> list[ObservationSummaryItem]:
    """Retrieve chronological standalone observation history for a company symbol."""
    basis_val = _validate_basis(basis)
    sym = symbol.strip().upper()
    if not sym:
        raise InvalidQueryError("Company symbol must not be empty.")
    with open_readonly_views(settings.data_root, ("observation_summary",)) as db:
        cur = db.execute(
            f"""
            SELECT {_OBS_SUMMARY_COLS}
            FROM observation_summary
            WHERE UPPER(symbol) = ? AND basis = ?
            ORDER BY fy_end_year ASC, id ASC
            """,
            [sym, basis_val],
        )
        rows = rows_to_dicts(cur)
    if not rows:
        raise ObservationNotFoundError(f"No observations found for company '{sym}' and basis '{basis_val}'.")
    return [ObservationSummaryItem(**row) for row in rows]


def get_primary_queue(
    settings: Settings,
    *,
    budget: int | None = None,
    fy_end_year: int | None = None,
    partition: str | None = None,
    alert_category: str | None = None,
    basis: str = "standalone",
    page: int = 1,
    page_size: int = 20,
    sort_by: str = "rank",
    sort_dir: str = "asc",
) -> PaginatedResult[PrimaryQueueItem]:
    """Retrieve the primary empirical-tail investigation queue with deterministic tie ordering."""
    basis_val = _validate_basis(basis)
    page, page_size, offset = _validate_pagination(page, page_size, settings.max_page_size)
    order_col, order_dir = _validate_sort(sort_by, sort_dir, QUEUE_SORTS)
    if budget is not None and budget not in REVIEW_BUDGETS:
        raise InvalidQueryError(f"Parameter 'budget' must be one of {REVIEW_BUDGETS}.")

    where_clauses = ["basis = ?"]
    params: list[Any] = [basis_val]
    if budget is not None:
        where_clauses.append(f"top_{budget} IS TRUE")
    if fy_end_year is not None:
        where_clauses.append("fy_end_year = ?")
        params.append(fy_end_year)
    if partition and partition.strip():
        where_clauses.append("partition = ?")
        params.append(partition.strip())
    if alert_category and alert_category.strip():
        where_clauses.append("alert_categories ILIKE ?")
        params.append(f"%{alert_category.strip()}%")
    where_sql = " AND ".join(where_clauses)

    with open_readonly_views(settings.data_root, ("enriched_primary_queue",)) as db:
        total = int(db.execute(f"SELECT COUNT(*) FROM enriched_primary_queue WHERE {where_sql}", params).fetchall()[0][0])
        dv_row = db.execute("SELECT MIN(dataset_version) FROM enriched_primary_queue").fetchall()[0][0]
        cur = db.execute(
            f"""
            SELECT {_QUEUE_COLS}
            FROM enriched_primary_queue
            WHERE {where_sql}
            ORDER BY {order_col} {order_dir} NULLS LAST, rank ASC, id ASC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        )
        items = [PrimaryQueueItem(**row) for row in rows_to_dicts(cur)]
    return PaginatedResult(
        items=items,
        pagination=PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=compute_total_pages(total, page_size),
        ),
        filters={
            "budget": budget,
            "fy_end_year": fy_end_year,
            "partition": partition or "",
            "alert_category": alert_category or "",
            "basis": basis_val,
            "sort_by": sort_by,
            "sort_dir": order_dir.lower(),
        },
        dataset_version=str(dv_row or ""),
    )


def get_observation_explanations(
    settings: Settings,
    observation_id: str,
    *,
    explanation_type: str | None = None,
    alert_category: str | None = None,
    basis: str = "standalone",
    page: int = 1,
    page_size: int = 50,
) -> PaginatedResult[ExplanationItem]:
    """Retrieve structured explanation records joined cleanly to a verified observation ID."""
    basis_val = _validate_basis(basis)
    page, page_size, offset = _validate_pagination(page, page_size, settings.max_page_size)
    obs_id = observation_id.strip()

    with open_readonly_views(settings.data_root, ("observation_summary", "observation_explanations")) as db:
        exists = db.execute(
            "SELECT 1 FROM observation_summary WHERE id = ? AND basis = ?",
            [obs_id, basis_val],
        ).fetchall()
        if not exists:
            raise ObservationNotFoundError(f"Observation '{obs_id}' not found for basis '{basis_val}'.")
        where_clauses = ["e.id = ?", "e.basis = ?"]
        params: list[Any] = [obs_id, basis_val]
        if explanation_type and explanation_type.strip():
            where_clauses.append("e.explanation_type = ?")
            params.append(explanation_type.strip())
        if alert_category and alert_category.strip():
            where_clauses.append("e.alert_category = ?")
            params.append(alert_category.strip())
        where_sql = " AND ".join(where_clauses)
        total = int(
            db.execute(
                f"""
                SELECT COUNT(*)
                FROM observation_explanations e
                INNER JOIN observation_summary s ON s.id = e.id AND s.basis = e.basis
                WHERE {where_sql}
                """,
                params,
            ).fetchall()[0][0]
        )
        dv_row = db.execute("SELECT MIN(dataset_version) FROM observation_summary").fetchall()[0][0]
        cur = db.execute(
            f"""
            SELECT e.explanation_id, e.id, e.symbol, CAST(e.fy_end_year AS INTEGER) AS fy_end_year,
                   e.basis, e.alert_category, e.explanation_type, e.feature_ids,
                   e.observed_value, e.reference_value, e.numerical_deviation, e.units,
                   e.is_primary_tail_driver, e.direction, e.headline, e.financial_interpretation,
                   e.supporting_evidence_ids, e.reference_population_type, e.applicable_method,
                   e.model_version, e.eligibility_status, e.limitations,
                   e.dataset_version, e.explanation_rule_version
            FROM observation_explanations e
            INNER JOIN observation_summary s ON s.id = e.id AND s.basis = e.basis
            WHERE {where_sql}
            ORDER BY e.explanation_type ASC, e.explanation_id ASC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        )
        items = [ExplanationItem(**row) for row in rows_to_dicts(cur)]
    return PaginatedResult(
        items=items,
        pagination=PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=compute_total_pages(total, page_size),
        ),
        filters={
            "id": obs_id,
            "explanation_type": explanation_type or "",
            "alert_category": alert_category or "",
            "basis": basis_val,
        },
        dataset_version=str(dv_row or ""),
    )


def get_observation_evidence_links(
    settings: Settings,
    observation_id: str,
    *,
    corrected_only: bool = False,
    basis: str = "standalone",
    page: int = 1,
    page_size: int = 50,
) -> PaginatedResult[EvidenceLinkItem]:
    """Retrieve source-field evidence provenance links for an observation ID."""
    basis_val = _validate_basis(basis)
    page, page_size, offset = _validate_pagination(page, page_size, settings.max_page_size)
    obs_id = observation_id.strip()

    with open_readonly_views(settings.data_root, ("observation_summary", "observation_evidence_links")) as db:
        exists = db.execute(
            "SELECT 1 FROM observation_summary WHERE id = ? AND basis = ?",
            [obs_id, basis_val],
        ).fetchall()
        if not exists:
            raise ObservationNotFoundError(f"Observation '{obs_id}' not found for basis '{basis_val}'.")
        where_clauses = ["v.id = ?", "v.basis = ?"]
        params: list[Any] = [obs_id, basis_val]
        if corrected_only:
            where_clauses.append("v.field_corrected IS TRUE")
        where_sql = " AND ".join(where_clauses)
        total = int(
            db.execute(
                f"""
                SELECT COUNT(*)
                FROM observation_evidence_links v
                INNER JOIN observation_summary s ON s.id = v.id AND s.basis = v.basis
                WHERE {where_sql}
                """,
                params,
            ).fetchall()[0][0]
        )
        dv_row = db.execute("SELECT MIN(dataset_version) FROM observation_summary").fetchall()[0][0]
        cur = db.execute(
            f"""
            SELECT v.evidence_link_id, v.id, v.symbol, CAST(v.fy_end_year AS INTEGER) AS fy_end_year,
                   v.basis, v.field, CAST(v.input_year AS INTEGER) AS input_year,
                   v.linked_features, v.document_id, v.document_title, v.source_edition,
                   v.original_extracted_value, v.corrected_value, v.selected_calculation_value,
                   v.financial_units, v.source_unit_flag, v.correction_ids, v.correction_version,
                   v.source_url, v.page_reference, v.source_availability_status,
                   v.verification_status, v.field_corrected, v.field_verified, v.unverified_zero,
                   v.dataset_version
            FROM observation_evidence_links v
            INNER JOIN observation_summary s ON s.id = v.id AND s.basis = v.basis
            WHERE {where_sql}
            ORDER BY v.field ASC, v.input_year ASC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        )
        items = [EvidenceLinkItem(**row) for row in rows_to_dicts(cur)]
    return PaginatedResult(
        items=items,
        pagination=PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=compute_total_pages(total, page_size),
        ),
        filters={"id": obs_id, "corrected_only": corrected_only, "basis": basis_val},
        dataset_version=str(dv_row or ""),
    )


def list_quality_withheld(
    settings: Settings,
    *,
    symbol: str | None = None,
    reason: str | None = None,
    fy_end_year: int | None = None,
    basis: str = "standalone",
    page: int = 1,
    page_size: int = 20,
    sort_by: str = "id",
    sort_dir: str = "asc",
) -> PaginatedResult[QualityReviewItem]:
    """Retrieve unranked quality-withheld observations for separate quality review."""
    basis_val = _validate_basis(basis)
    page, page_size, offset = _validate_pagination(page, page_size, settings.max_page_size)
    order_col, order_dir = _validate_sort(sort_by, sort_dir, QUALITY_SORTS)

    where_clauses = ["basis = ?"]
    params: list[Any] = [basis_val]
    if symbol and symbol.strip():
        where_clauses.append("UPPER(symbol) = ?")
        params.append(symbol.strip().upper())
    if reason and reason.strip():
        where_clauses.append("review_reason_codes ILIKE ?")
        params.append(f"%{reason.strip()}%")
    if fy_end_year is not None:
        where_clauses.append("fy_end_year = ?")
        params.append(fy_end_year)
    where_sql = " AND ".join(where_clauses)

    with open_readonly_views(settings.data_root, ("quality_review_explanations",)) as db:
        total = int(
            db.execute(f"SELECT COUNT(*) FROM quality_review_explanations WHERE {where_sql}", params).fetchall()[0][0]
        )
        dv_row = db.execute("SELECT MIN(dataset_version) FROM quality_review_explanations").fetchall()[0][0]
        cur = db.execute(
            f"""
            SELECT explanation_id, id, symbol, CAST(fy_end_year AS INTEGER) AS fy_end_year,
                   basis, queue_type, CAST(anomaly_rank AS INTEGER) AS anomaly_rank,
                   withholding_reason, review_reason_codes, review_reason_descriptions,
                   withheld_features, missing_source_fields, restricted_source_fields,
                   invalid_period_fields, unverified_zero_fields, correction_ids,
                   supporting_evidence_ids, evidence_url, headline, financial_interpretation,
                   limitations, dataset_version
            FROM quality_review_explanations
            WHERE {where_sql}
            ORDER BY {order_col} {order_dir}, id ASC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        )
        items = [QualityReviewItem(**row) for row in rows_to_dicts(cur)]
    return PaginatedResult(
        items=items,
        pagination=PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=compute_total_pages(total, page_size),
        ),
        filters={
            "symbol": symbol or "",
            "reason": reason or "",
            "fy_end_year": fy_end_year,
            "basis": basis_val,
            "sort_by": sort_by,
            "sort_dir": order_dir.lower(),
        },
        dataset_version=str(dv_row or ""),
    )


def list_historical_cases(
    settings: Settings,
    *,
    symbol: str | None = None,
    outcome_category: str | None = None,
    in_panel_only: bool = False,
    case_source_phase: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> PaginatedResult[HistoricalCaseItem]:
    """Retrieve authoritative archived historical case investigations."""
    page, page_size, offset = _validate_pagination(page, page_size, settings.max_page_size)
    where_clauses = ["1=1"]
    params: list[Any] = []
    if symbol and symbol.strip():
        where_clauses.append("UPPER(symbol) = ?")
        params.append(symbol.strip().upper())
    if outcome_category and outcome_category.strip():
        where_clauses.append("outcome_category = ?")
        params.append(outcome_category.strip())
    if in_panel_only:
        where_clauses.append("in_application_panel IS TRUE")
    if case_source_phase and case_source_phase.strip():
        where_clauses.append("case_source_phase = ?")
        params.append(case_source_phase.strip())
    where_sql = " AND ".join(where_clauses)

    with open_readonly_views(settings.data_root, ("historical_case_investigations",)) as db:
        total = int(
            db.execute(f"SELECT COUNT(*) FROM historical_case_investigations WHERE {where_sql}", params).fetchall()[0][0]
        )
        dv_row = db.execute("SELECT MIN(dataset_version) FROM historical_case_investigations").fetchall()[0][0]
        cur = db.execute(
            f"""
            SELECT case_id, id, symbol, company_name, CAST(fy_end_year AS INTEGER) AS fy_end_year,
                   basis, case_source_phase, selection_reason, context_label,
                   outcome_classification, outcome_category, finding_summary, limitations,
                   original_questions, source_document_keys, source_url, source_pages,
                   source_availability, review_state, in_application_panel,
                   application_population_status, automatic_new_investigation, dataset_version
            FROM historical_case_investigations
            WHERE {where_sql}
            ORDER BY case_source_phase ASC, id ASC, case_id ASC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        )
        items = [HistoricalCaseItem(**row) for row in rows_to_dicts(cur)]
    return PaginatedResult(
        items=items,
        pagination=PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=compute_total_pages(total, page_size),
        ),
        filters={
            "symbol": symbol or "",
            "outcome_category": outcome_category or "",
            "in_panel_only": in_panel_only,
            "case_source_phase": case_source_phase or "",
        },
        dataset_version=str(dv_row or ""),
    )
