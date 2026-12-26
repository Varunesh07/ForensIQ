"""Phase 2B DuckDB domain queries for overview, explorer, anomalies, quality, and research."""
from __future__ import annotations

import json
from typing import Any

from .config import Settings
from .database import compute_total_pages, open_readonly_views, rows_to_dicts
from .errors import InvalidQueryError, ObservationNotFoundError
from .queries import (
    QUEUE_SORTS,
    REVIEW_BUDGETS,
    _validate_basis,
    _validate_pagination,
    _validate_sort,
)

_ALLOWED_PEER_STATUS = ("industry_supported", "pooled_fallback", "mixed_fallback")
_ALLOWED_HISTORY_STATUS = ("insufficient_history", "adjacent_prior", "rolling_history", "quality_or_scope_withheld")
_ALLOWED_POP_STATUS = ("scored_candidate", "reference_only", "quality_withheld")
_ALLOWED_AGREEMENT = ("both", "statistical_only", "isolation_only", "neither")

# Safe financial feature columns returned for company history and observation details.
_KEY_FEATURE_COLS = (
    "sales_growth",
    "net_margin",
    "asset_growth",
    "ocf_assets",
    "accruals",
    "ROA",
    "ROE",
    "current_ratio",
    "ocf_margin",
    "asset_turnover",
    "receivables_growth",
    "inventory_growth",
    "tr_gap",
    "stock_gap",
    "equity_assets",
    "nwc_assets",
    "pbt_margin",
    "fcf_margin",
)


def _feature_select_sql(alias: str = "ef") -> str:
    return ", ".join(f'{alias}."{c}"' for c in _KEY_FEATURE_COLS)


# ---------------------------------------------------------------------------
# Overview APIs
# ---------------------------------------------------------------------------

def get_overview(settings: Settings) -> dict[str, Any]:
    """SQL-aggregated dataset, coverage, alert, model, and provenance overview."""
    with open_readonly_views(
        settings.data_root,
        (
            "observation_summary",
            "financial_alerts",
            "enriched_primary_queue",
            "observation_evidence_links",
            "historical_case_investigations",
            "isolation_forest_scores",
            "ridge_cash_predictions",
        ),
        csv_names=("feature_coverage", "model_agreement_summary"),
    ) as db:
        pop = rows_to_dicts(
            db.execute(
                """
                SELECT
                    COUNT(*) AS extended_observations,
                    COUNT(DISTINCT symbol) AS companies,
                    SUM(CASE WHEN core_eligible THEN 1 ELSE 0 END) AS core_eligible_observations,
                    COUNT(DISTINCT CASE WHEN core_eligible THEN symbol END) AS core_eligible_companies,
                    SUM(CASE WHEN population_status = 'reference_only' THEN 1 ELSE 0 END) AS reference_only_observations,
                    SUM(CASE WHEN population_status = 'scored_candidate' THEN 1 ELSE 0 END) AS scored_observations,
                    SUM(CASE WHEN population_status = 'quality_withheld' THEN 1 ELSE 0 END) AS quality_withheld_observations,
                    SUM(CASE WHEN population_status = 'scored_candidate' AND fy_end_year = 2023 THEN 1 ELSE 0 END) AS validation_fy2023_observations,
                    SUM(CASE WHEN population_status = 'scored_candidate' AND fy_end_year >= 2024 THEN 1 ELSE 0 END) AS historical_test_fy2024_26_observations,
                    SUM(CASE WHEN peer_support_status = 'industry_supported' THEN 1 ELSE 0 END) AS industry_supported_observations,
                    SUM(CASE WHEN peer_support_status = 'pooled_fallback' THEN 1 ELSE 0 END) AS pooled_fallback_observations,
                    SUM(CASE WHEN receivables_gap_eligible THEN 1 ELSE 0 END) AS receivables_gap_eligible,
                    SUM(CASE WHEN inventory_gap_eligible THEN 1 ELSE 0 END) AS inventory_gap_eligible,
                    SUM(CASE WHEN both_working_capital_gaps_eligible THEN 1 ELSE 0 END) AS both_wc_gaps_eligible,
                    SUM(CASE WHEN both_working_capital_gaps_eligible AND core_eligible THEN 1 ELSE 0 END) AS both_wc_gaps_core_eligible,
                    SUM(CASE WHEN population_status = 'scored_candidate' AND alert_count > 0 THEN 1 ELSE 0 END) AS scored_with_at_least_one_alert,
                    MIN(CAST(fy_end_year AS INTEGER)) AS first_fy,
                    MAX(CAST(fy_end_year AS INTEGER)) AS last_fy,
                    MIN(dataset_version) AS dataset_version,
                    MIN(scoring_version) AS scoring_version,
                    MIN(model_version) AS model_version,
                    MIN(explanation_rule_version) AS explanation_rule_version
                FROM observation_summary
                """
            )
        )[0]

        tie_stats = rows_to_dicts(
            db.execute(
                """
                SELECT
                    COUNT(DISTINCT "Tail") AS unique_tail_scores,
                    SUM(CASE WHEN is_tied THEN 1 ELSE 0 END) AS tied_observations,
                    MAX(CAST(tie_count AS INTEGER)) AS max_tie_count
                FROM enriched_primary_queue
                """
            )
        )[0]

        ml_stats = rows_to_dicts(
            db.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM isolation_forest_scores) AS isolation_forest_scored,
                    SUM(CASE WHEN ridge_prediction_eligible THEN 1 ELSE 0 END) AS ridge_supported_predictions,
                    SUM(CASE WHEN NOT ridge_prediction_eligible THEN 1 ELSE 0 END) AS ridge_unsupported_predictions
                FROM ridge_cash_predictions
                """
            )
        )[0]

        alert_totals = rows_to_dicts(
            db.execute(
                """
                SELECT
                    COUNT(*) AS alert_records,
                    COUNT(DISTINCT id) AS distinct_observations,
                    COUNT(DISTINCT symbol) AS distinct_companies
                FROM financial_alerts
                """
            )
        )[0]

        alert_categories = rows_to_dicts(
            db.execute(
                """
                SELECT
                    alert_category,
                    MIN(alert_role) AS alert_role,
                    COUNT(*) AS alert_records,
                    COUNT(DISTINCT id) AS distinct_observations,
                    COUNT(DISTINCT symbol) AS distinct_companies
                FROM financial_alerts
                GROUP BY alert_category
                ORDER BY alert_category ASC
                """
            )
        )

        history_coverage = rows_to_dicts(
            db.execute(
                """
                SELECT history_status, COUNT(*) AS observations
                FROM observation_summary
                GROUP BY history_status
                ORDER BY history_status ASC
                """
            )
        )

        evidence_cov = rows_to_dicts(
            db.execute(
                """
                SELECT
                    COUNT(*) AS total_links,
                    SUM(CASE WHEN source_availability_status = 'no_source_document_linked' THEN 1 ELSE 0 END) AS unlinked_links,
                    SUM(CASE WHEN source_availability_status <> 'no_source_document_linked' THEN 1 ELSE 0 END) AS document_linked_links,
                    SUM(CASE WHEN field_corrected THEN 1 ELSE 0 END) AS corrected_links
                FROM observation_evidence_links
                """
            )
        )[0]

        review_budgets = rows_to_dicts(
            db.execute(
                """
                SELECT
                    CAST(budget AS INTEGER) AS budget,
                    CAST("both" AS INTEGER) AS both_methods,
                    CAST(statistical_only AS INTEGER) AS statistical_only,
                    CAST(isolation_only AS INTEGER) AS isolation_only,
                    CAST(neither AS INTEGER) AS neither
                FROM model_agreement_summary
                ORDER BY budget ASC
                """
            )
        )

        feature_cov = rows_to_dicts(
            db.execute(
                """
                SELECT feature, role,
                       CAST(calculable AS INTEGER) AS calculable,
                       CAST(eligible AS INTEGER) AS eligible,
                       CAST(eligible_companies AS INTEGER) AS eligible_companies,
                       CAST(missing AS INTEGER) AS missing
                FROM feature_coverage
                ORDER BY role ASC, feature ASC
                """
            )
        )

        case_counts = rows_to_dicts(
            db.execute(
                """
                SELECT
                    COUNT(*) AS total_cases,
                    SUM(CASE WHEN in_application_panel THEN 1 ELSE 0 END) AS in_panel_cases,
                    SUM(CASE WHEN NOT in_application_panel THEN 1 ELSE 0 END) AS outside_panel_cases
                FROM historical_case_investigations
                """
            )
        )[0]

    return {
        "feed_type": "historical_offline_snapshot",
        "reporting_basis": "standalone",
        "versions": {
            "dataset_version": pop.pop("dataset_version"),
            "scoring_version": pop.pop("scoring_version"),
            "model_version": pop.pop("model_version"),
            "explanation_rule_version": pop.pop("explanation_rule_version"),
        },
        "populations": pop,
        "ties": tie_stats,
        "models": ml_stats,
        "alerts": {
            "totals": alert_totals,
            "by_category": alert_categories,
            "note": "Alert record counts are one-to-many per observation and must not be read as distinct anomalous companies.",
        },
        "history_coverage": history_coverage,
        "evidence_coverage": {
            **evidence_cov,
            "note": "Most provenance links represent dataset extraction without a linked annual report document.",
        },
        "review_budgets": review_budgets,
        "feature_coverage": feature_cov,
        "historical_cases": case_counts,
    }


def get_overview_trends(settings: Settings) -> dict[str, Any]:
    """Annual fiscal-year coverage and alert trend table (FY2018-FY2026)."""
    with open_readonly_views(settings.data_root, ("observation_summary", "financial_alerts")) as db:
        dv = db.execute("SELECT MIN(dataset_version) FROM observation_summary").fetchall()[0][0]
        years = rows_to_dicts(
            db.execute(
                """
                WITH obs_y AS (
                    SELECT
                        CAST(fy_end_year AS INTEGER) AS fy_end_year,
                        COUNT(*) AS total_observations,
                        COUNT(DISTINCT symbol) AS companies,
                        SUM(CASE WHEN core_eligible THEN 1 ELSE 0 END) AS core_eligible,
                        SUM(CASE WHEN population_status = 'reference_only' THEN 1 ELSE 0 END) AS reference_only,
                        SUM(CASE WHEN population_status = 'scored_candidate' THEN 1 ELSE 0 END) AS scored_candidates,
                        SUM(CASE WHEN population_status = 'quality_withheld' THEN 1 ELSE 0 END) AS quality_withheld,
                        SUM(CASE WHEN population_status = 'scored_candidate' AND alert_count > 0 THEN 1 ELSE 0 END) AS scored_with_alerts,
                        SUM(CASE WHEN peer_support_status = 'industry_supported' THEN 1 ELSE 0 END) AS industry_supported,
                        SUM(CASE WHEN peer_support_status = 'pooled_fallback' THEN 1 ELSE 0 END) AS pooled_fallback
                    FROM observation_summary
                    GROUP BY fy_end_year
                ),
                al_y AS (
                    SELECT
                        CAST(fy_end_year AS INTEGER) AS fy_end_year,
                        COUNT(*) AS alert_records,
                        COUNT(DISTINCT id) AS distinct_alerted_observations
                    FROM financial_alerts
                    GROUP BY fy_end_year
                )
                SELECT
                    o.*,
                    COALESCE(a.alert_records, 0) AS alert_records,
                    COALESCE(a.distinct_alerted_observations, 0) AS distinct_alerted_observations
                FROM obs_y o
                LEFT JOIN al_y a USING (fy_end_year)
                ORDER BY o.fy_end_year ASC
                """
            )
        )
    return {
        "feed_type": "historical_offline_snapshot",
        "dataset_version": str(dv or ""),
        "years": years,
    }


def get_overview_distributions(settings: Settings) -> dict[str, Any]:
    """Primary empirical tail histogram, alert distributions, and peer/agreement breakdowns."""
    with open_readonly_views(
        settings.data_root,
        ("enriched_primary_queue", "observation_summary", "financial_alerts"),
    ) as db:
        dv = db.execute("SELECT MIN(dataset_version) FROM observation_summary").fetchall()[0][0]
        tail_bins = rows_to_dicts(
            db.execute(
                """
                SELECT
                    LEAST(CAST(FLOOR("Tail" * 10) AS INTEGER), 9) AS bin_index,
                    ROUND(LEAST(CAST(FLOOR("Tail" * 10) AS INTEGER), 9) * 0.1, 1) AS bin_start,
                    ROUND((LEAST(CAST(FLOOR("Tail" * 10) AS INTEGER), 9) + 1) * 0.1, 1) AS bin_end,
                    COUNT(*) AS observations
                FROM enriched_primary_queue
                GROUP BY 1, 2, 3
                ORDER BY 1 ASC
                """
            )
        )
        peer_dist = rows_to_dicts(
            db.execute(
                """
                SELECT peer_support_status, COUNT(*) AS observations
                FROM observation_summary
                GROUP BY 1
                ORDER BY 1 ASC
                """
            )
        )
        agreement_dist = rows_to_dicts(
            db.execute(
                """
                SELECT agreement_20, COUNT(*) AS observations
                FROM enriched_primary_queue
                GROUP BY 1
                ORDER BY 1 ASC
                """
            )
        )
        alert_cat_dist = rows_to_dicts(
            db.execute(
                """
                SELECT
                    alert_category,
                    COUNT(*) AS alert_records,
                    COUNT(DISTINCT id) AS distinct_observations,
                    COUNT(DISTINCT symbol) AS distinct_companies
                FROM financial_alerts
                GROUP BY 1
                ORDER BY alert_records DESC, alert_category ASC
                """
            )
        )
    return {
        "feed_type": "historical_offline_snapshot",
        "dataset_version": str(dv or ""),
        "primary_tail_histogram": tail_bins,
        "peer_support_distribution": peer_dist,
        "top20_agreement_distribution": agreement_dist,
        "alert_category_distribution": alert_cat_dist,
    }


# ---------------------------------------------------------------------------
# Company Explorer APIs
# ---------------------------------------------------------------------------

def list_companies_filtered(
    settings: Settings,
    *,
    search: str | None = None,
    fy_end_year: int | None = None,
    core_eligible: bool | None = None,
    population_status: str | None = None,
    basis: str = "standalone",
    page: int = 1,
    page_size: int = 20,
    sort_by: str = "symbol",
    sort_dir: str = "asc",
) -> dict[str, Any]:
    """Filtered company listing preserving standalone basis and excluding restricted industry labels."""
    basis_val = _validate_basis(basis)
    page, page_size, offset = _validate_pagination(page, page_size, settings.max_page_size)
    allowlist = {
        "symbol": "symbol",
        "company_name": "company_name",
        "observation_count": "observation_count",
        "best_rank": "best_rank",
        "last_fy": "last_fy",
    }
    order_col, order_dir = _validate_sort(sort_by, sort_dir, allowlist)
    if population_status and population_status not in _ALLOWED_POP_STATUS:
        raise InvalidQueryError(f"Invalid population_status '{population_status}'.")

    where_clauses = ["basis = ?"]
    params: list[Any] = [basis_val]
    if search and search.strip():
        pat = f"%{search.strip()}%"
        where_clauses.append("(symbol ILIKE ? OR company_name ILIKE ?)")
        params.extend([pat, pat])
    if fy_end_year is not None:
        where_clauses.append("fy_end_year = ?")
        params.append(fy_end_year)
    if core_eligible is not None:
        where_clauses.append("core_eligible IS TRUE" if core_eligible else "core_eligible IS FALSE")
    if population_status:
        where_clauses.append("population_status = ?")
        params.append(population_status)
    where_sql = " AND ".join(where_clauses)

    cte = f"""
        WITH company_agg AS (
            SELECT
                symbol,
                MIN(company_name) AS company_name,
                basis,
                COUNT(*) AS observation_count,
                MIN(CAST(fy_end_year AS INTEGER)) AS first_fy,
                MAX(CAST(fy_end_year AS INTEGER)) AS last_fy,
                SUM(CASE WHEN population_status = 'scored_candidate' THEN 1 ELSE 0 END) AS scored_count,
                SUM(CASE WHEN population_status = 'reference_only' THEN 1 ELSE 0 END) AS reference_only_count,
                SUM(CASE WHEN population_status = 'quality_withheld' THEN 1 ELSE 0 END) AS quality_withheld_count,
                CAST(MIN(rank) AS INTEGER) AS best_rank,
                BOOL_OR(has_historical_case) AS has_historical_case
            FROM observation_summary
            WHERE {where_sql}
            GROUP BY symbol, basis
        )
    """
    with open_readonly_views(settings.data_root, ("observation_summary",)) as db:
        total = int(db.execute(f"{cte} SELECT COUNT(*) FROM company_agg", params).fetchall()[0][0])
        dv = db.execute("SELECT MIN(dataset_version) FROM observation_summary").fetchall()[0][0]
        items = rows_to_dicts(
            db.execute(
                f"""
                {cte}
                SELECT * FROM company_agg
                ORDER BY {order_col} {order_dir} NULLS LAST, symbol ASC
                LIMIT ? OFFSET ?
                """,
                [*params, page_size, offset],
            )
        )
    return {
        "items": items,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total_items": total,
            "total_pages": compute_total_pages(total, page_size),
        },
        "filters": {
            "search": search or "",
            "fy_end_year": fy_end_year,
            "core_eligible": core_eligible,
            "population_status": population_status or "",
            "basis": basis_val,
            "sort_by": sort_by,
            "sort_dir": order_dir.lower(),
        },
        "dataset_version": str(dv or ""),
    }


def get_company_detail(settings: Settings, company_id: str, *, basis: str = "standalone") -> dict[str, Any]:
    """Return company catalog metadata, fiscal coverage, and population counts (no restricted industry)."""
    basis_val = _validate_basis(basis)
    sym = company_id.strip().upper()
    if not sym:
        raise InvalidQueryError("Company identifier must not be empty.")
    with open_readonly_views(settings.data_root, ("observation_summary",)) as db:
        rows = rows_to_dicts(
            db.execute(
                """
                SELECT
                    symbol,
                    MIN(company_name) AS company_name,
                    basis,
                    COUNT(*) AS observation_count,
                    MIN(CAST(fy_end_year AS INTEGER)) AS first_fy,
                    MAX(CAST(fy_end_year AS INTEGER)) AS last_fy,
                    SUM(CASE WHEN core_eligible THEN 1 ELSE 0 END) AS core_eligible_count,
                    SUM(CASE WHEN population_status = 'scored_candidate' THEN 1 ELSE 0 END) AS scored_count,
                    SUM(CASE WHEN population_status = 'reference_only' THEN 1 ELSE 0 END) AS reference_only_count,
                    SUM(CASE WHEN population_status = 'quality_withheld' THEN 1 ELSE 0 END) AS quality_withheld_count,
                    CAST(MIN(rank) AS INTEGER) AS best_rank,
                    SUM(CAST(alert_count AS INTEGER)) AS total_alert_records,
                    BOOL_OR(has_historical_case) AS has_historical_case,
                    MIN(dataset_version) AS dataset_version
                FROM observation_summary
                WHERE UPPER(symbol) = ? AND basis = ?
                GROUP BY symbol, basis
                """,
                [sym, basis_val],
            )
        )
        if not rows:
            raise ObservationNotFoundError(f"Company '{sym}' not found for basis '{basis_val}'.")
        years = [
            int(r[0])
            for r in db.execute(
                "SELECT CAST(fy_end_year AS INTEGER) FROM observation_summary WHERE UPPER(symbol) = ? AND basis = ? ORDER BY 1 ASC",
                [sym, basis_val],
            ).fetchall()
        ]
    detail = rows[0]
    detail["available_fiscal_years"] = years
    detail["interpolation_applied"] = False
    return detail


def get_company_financial_history(settings: Settings, company_id: str, *, basis: str = "standalone") -> dict[str, Any]:
    """Chronological standalone financial features and historical indicators (no interpolation)."""
    basis_val = _validate_basis(basis)
    sym = company_id.strip().upper()
    if not sym:
        raise InvalidQueryError("Company identifier must not be empty.")
    with open_readonly_views(
        settings.data_root,
        ("observation_summary", "extended_features", "historical_indicators"),
    ) as db:
        rows = rows_to_dicts(
            db.execute(
                f"""
                SELECT
                    s.id, s.symbol, s.company_name, CAST(s.fy_end_year AS INTEGER) AS fy_end_year,
                    s.basis, s.population_status, s.core_eligible,
                    CAST(s.rank AS INTEGER) AS rank, s."Tail",
                    s.history_status, CAST(s.prior_consecutive AS INTEGER) AS prior_consecutive,
                    h.previous_id, h.repeated_negative_cash, h.repeat_positive_accruals,
                    h.consecutive_margin_decline, h.repeated_top20_annual_tail,
                    h.margin_drop, h.cash_drop, h.efficiency_drop, h.liquidity_drop,
                    {_feature_select_sql('ef')},
                    s.receivables_gap_eligible, s.inventory_gap_eligible, s.TR_override
                FROM observation_summary s
                INNER JOIN extended_features ef ON ef.id = s.id AND ef.basis = s.basis
                LEFT JOIN historical_indicators h ON h.id = s.id AND h.basis = s.basis
                WHERE UPPER(s.symbol) = ? AND s.basis = ?
                ORDER BY s.fy_end_year ASC, s.id ASC
                """,
                [sym, basis_val],
            )
        )
    if not rows:
        raise ObservationNotFoundError(f"Company '{sym}' not found for basis '{basis_val}'.")
    return {
        "symbol": rows[0]["symbol"],
        "company_name": rows[0]["company_name"],
        "basis": basis_val,
        "interpolation_applied": False,
        "units_note": "Ratios and growth rates are decimal fractions (0.10 = 10%); current_ratio and asset_turnover are multiples.",
        "items": rows,
    }


def get_company_observations(
    settings: Settings,
    company_id: str,
    *,
    fy_end_year: int | None = None,
    core_eligible: bool | None = None,
    population_status: str | None = None,
    basis: str = "standalone",
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    """Paginated observations belonging to a single company."""
    basis_val = _validate_basis(basis)
    page, page_size, offset = _validate_pagination(page, page_size, settings.max_page_size)
    sym = company_id.strip().upper()
    if population_status and population_status not in _ALLOWED_POP_STATUS:
        raise InvalidQueryError(f"Invalid population_status '{population_status}'.")

    with open_readonly_views(settings.data_root, ("observation_summary",)) as db:
        exists = db.execute(
            "SELECT 1 FROM observation_summary WHERE UPPER(symbol) = ? AND basis = ? LIMIT 1",
            [sym, basis_val],
        ).fetchall()
        if not exists:
            raise ObservationNotFoundError(f"Company '{sym}' not found for basis '{basis_val}'.")

        where_clauses = ["UPPER(symbol) = ?", "basis = ?"]
        params: list[Any] = [sym, basis_val]
        if fy_end_year is not None:
            where_clauses.append("fy_end_year = ?")
            params.append(fy_end_year)
        if core_eligible is not None:
            where_clauses.append("core_eligible IS TRUE" if core_eligible else "core_eligible IS FALSE")
        if population_status:
            where_clauses.append("population_status = ?")
            params.append(population_status)
        where_sql = " AND ".join(where_clauses)
        total = int(db.execute(f"SELECT COUNT(*) FROM observation_summary WHERE {where_sql}", params).fetchall()[0][0])
        dv = db.execute("SELECT MIN(dataset_version) FROM observation_summary").fetchall()[0][0]
        items = rows_to_dicts(
            db.execute(
                f"""
                SELECT id, symbol, company_name, CAST(fy_end_year AS INTEGER) AS fy_end_year,
                       basis, partition, population_status, core_eligible, core_quality_status,
                       withholding_reason, "Tail", CAST(rank AS INTEGER) AS rank,
                       peer_support_status, history_status, CAST(if_rank AS INTEGER) AS if_rank,
                       ridge_prediction_eligible, CAST(alert_count AS INTEGER) AS alert_count,
                       alert_categories, has_historical_case
                FROM observation_summary
                WHERE {where_sql}
                ORDER BY fy_end_year ASC, id ASC
                LIMIT ? OFFSET ?
                """,
                [*params, page_size, offset],
            )
        )
    return {
        "items": items,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total_items": total,
            "total_pages": compute_total_pages(total, page_size),
        },
        "dataset_version": str(dv or ""),
    }


def get_company_peers(
    settings: Settings,
    company_id: str,
    *,
    fy_end_year: int | None = None,
    basis: str = "standalone",
) -> dict[str, Any]:
    """Peer or pooled-fallback comparisons for a company (no restricted industry label exposed)."""
    basis_val = _validate_basis(basis)
    sym = company_id.strip().upper()
    with open_readonly_views(settings.data_root, ("observation_summary", "industry_comparisons")) as db:
        exists = db.execute(
            "SELECT 1 FROM observation_summary WHERE UPPER(symbol) = ? AND basis = ? LIMIT 1",
            [sym, basis_val],
        ).fetchall()
        if not exists:
            raise ObservationNotFoundError(f"Company '{sym}' not found for basis '{basis_val}'.")
        where_clauses = ["UPPER(s.symbol) = ?", "s.basis = ?"]
        params: list[Any] = [sym, basis_val]
        if fy_end_year is not None:
            where_clauses.append("s.fy_end_year = ?")
            params.append(fy_end_year)
        rows = rows_to_dicts(
            db.execute(
                f"""
                SELECT
                    ic.id, CAST(ic.fy_end_year AS INTEGER) AS fy_end_year,
                    ic.feature, ic.value,
                    CASE WHEN ic.peer_reference LIKE 'industry:%' AND COALESCE(ic.peer_fallback_reason, '') = ''
                         THEN 'industry_supported' ELSE 'pooled_fallback' END AS reference_population_type,
                    ic.peer_fallback_reason,
                    CAST(ic.industry_rows AS INTEGER) AS industry_rows_available,
                    CAST(ic.industry_companies AS INTEGER) AS industry_companies_available,
                    CAST(ic.peer_reference_n AS INTEGER) AS peer_reference_n,
                    CAST(ic.peer_reference_companies AS INTEGER) AS peer_reference_companies,
                    CAST(ic.peer_reference_first_year AS INTEGER) AS peer_reference_first_year,
                    CAST(ic.peer_reference_last_year AS INTEGER) AS peer_reference_last_year,
                    ic.peer_median, ic.peer_q25, ic.peer_q75,
                    ic.peer_mid_percentile, ic.peer_deviation
                FROM industry_comparisons ic
                INNER JOIN observation_summary s ON s.id = ic.id
                WHERE {" AND ".join(where_clauses)}
                ORDER BY ic.fy_end_year ASC, ic.feature ASC
                """,
                params,
            )
        )
    return {
        "symbol": sym,
        "basis": basis_val,
        "minimum_industry_support": {"observations": 25, "companies": 8},
        "limitation": "Pooled fallback comparisons must not be interpreted as industry-specific comparisons.",
        "comparisons": rows,
    }


# ---------------------------------------------------------------------------
# Anomaly Intelligence & Observation Detail APIs
# ---------------------------------------------------------------------------

def query_anomalies(
    settings: Settings,
    *,
    budget: int | None = None,
    fy_end_year: int | None = None,
    partition: str | None = None,
    symbol: str | None = None,
    alert_category: str | None = None,
    peer_support_status: str | None = None,
    agreement_20: str | None = None,
    history_status: str | None = None,
    basis: str = "standalone",
    page: int = 1,
    page_size: int = 20,
    sort_by: str = "rank",
    sort_dir: str = "asc",
) -> dict[str, Any]:
    """Filtered anomaly queue keeping original global ranks untouched plus separate filtered_position."""
    basis_val = _validate_basis(basis)
    page, page_size, offset = _validate_pagination(page, page_size, settings.max_page_size)
    order_col, order_dir = _validate_sort(sort_by, sort_dir, QUEUE_SORTS)
    if budget is not None and budget not in REVIEW_BUDGETS:
        raise InvalidQueryError(f"Parameter 'budget' must be one of {REVIEW_BUDGETS}.")
    if peer_support_status and peer_support_status not in _ALLOWED_PEER_STATUS:
        raise InvalidQueryError(f"Invalid peer_support_status '{peer_support_status}'.")
    if agreement_20 and agreement_20 not in _ALLOWED_AGREEMENT:
        raise InvalidQueryError(f"Invalid agreement_20 '{agreement_20}'.")
    if history_status and history_status not in _ALLOWED_HISTORY_STATUS:
        raise InvalidQueryError(f"Invalid history_status '{history_status}'.")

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
    if symbol and symbol.strip():
        where_clauses.append("UPPER(symbol) = ?")
        params.append(symbol.strip().upper())
    if alert_category and alert_category.strip():
        where_clauses.append("alert_categories ILIKE ?")
        params.append(f"%{alert_category.strip()}%")
    if peer_support_status:
        where_clauses.append("peer_support_status = ?")
        params.append(peer_support_status)
    if agreement_20:
        where_clauses.append("agreement_20 = ?")
        params.append(agreement_20)
    if history_status:
        where_clauses.append("history_status = ?")
        params.append(history_status)
    where_sql = " AND ".join(where_clauses)

    with open_readonly_views(settings.data_root, ("enriched_primary_queue",)) as db:
        total = int(db.execute(f"SELECT COUNT(*) FROM enriched_primary_queue WHERE {where_sql}", params).fetchall()[0][0])
        dv = db.execute("SELECT MIN(dataset_version) FROM enriched_primary_queue").fetchall()[0][0]
        rows = rows_to_dicts(
            db.execute(
                f"""
                SELECT
                    id, symbol, company_name, CAST(fy_end_year AS INTEGER) AS fy_end_year, basis,
                    partition, "Tail", CAST(rank AS INTEGER) AS global_rank,
                    CAST(rank AS INTEGER) AS rank,
                    CAST(ROW_NUMBER() OVER (ORDER BY {order_col} {order_dir} NULLS LAST, rank ASC, id ASC) AS INTEGER) AS filtered_position,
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
                FROM enriched_primary_queue
                WHERE {where_sql}
                ORDER BY {order_col} {order_dir} NULLS LAST, rank ASC, id ASC
                LIMIT ? OFFSET ?
                """,
                [*params, page_size, offset],
            )
        )
    return {
        "items": rows,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total_items": total,
            "total_pages": compute_total_pages(total, page_size),
        },
        "ranking_note": "global_rank and rank always reflect the fixed 617-row empirical-tail queue; filtered_position reflects position within the current filter only.",
        "dataset_version": str(dv or ""),
    }


def get_anomaly_detail(settings: Settings, observation_id: str, *, basis: str = "standalone") -> dict[str, Any]:
    """Rich detail for a scored candidate (returns 404 for non-scored rows)."""
    basis_val = _validate_basis(basis)
    obs_id = observation_id.strip()
    with open_readonly_views(
        settings.data_root,
        ("enriched_primary_queue", "statistical_contributions", "historical_indicators", "financial_alerts"),
    ) as db:
        rows = rows_to_dicts(
            db.execute(
                """
                SELECT
                    id, symbol, company_name, CAST(fy_end_year AS INTEGER) AS fy_end_year, basis,
                    partition, "Tail", CAST(rank AS INTEGER) AS rank,
                    CAST(tie_start_rank AS INTEGER) AS tie_start_rank,
                    CAST(tie_count AS INTEGER) AS tie_count,
                    tie_group_id, is_tied, top_5, top_10, top_20, top_50,
                    primary_tail_drivers, headline_summary, tie_explanation, tie_policy_note,
                    "Zmax", "Zmean", "MAD", "IQR", "Ztwo", "Peer",
                    peer_support_status, history_status, CAST(prior_consecutive AS INTEGER) AS prior_consecutive,
                    if_anomaly_score, CAST(if_rank AS INTEGER) AS if_rank, if_top_20, agreement_20,
                    if_top_shift_summary, ridge_prediction_eligible, actual_cash_yield,
                    ridge_expected_cash_yield, ridge_cash_residual,
                    CAST(ridge_weak_cash_rank AS INTEGER) AS ridge_weak_cash_rank,
                    ridge_eligibility_reason, median_cash_prediction, cash_summary,
                    receivables_gap_eligible, inventory_gap_eligible, both_working_capital_gaps_eligible,
                    TR_override, CAST(alert_count AS INTEGER) AS alert_count, alert_categories,
                    CAST(explanation_count AS INTEGER) AS explanation_count,
                    CAST(question_count AS INTEGER) AS question_count,
                    CAST(evidence_link_count AS INTEGER) AS evidence_link_count,
                    has_historical_case, historical_case_outcome,
                    dataset_version, scoring_version, model_version, explanation_rule_version
                FROM enriched_primary_queue
                WHERE id = ? AND basis = ?
                """,
                [obs_id, basis_val],
            )
        )
        if not rows:
            raise ObservationNotFoundError(
                f"Scored anomaly '{obs_id}' not found. Use /api/v1/observations/{obs_id} for reference-only or quality-withheld records."
            )
        contributions = rows_to_dicts(
            db.execute(
                """
                SELECT feature, value, direction, median, q10, q25, q75, q90,
                       empirical_signed, tail_directional, z, z_directional, z_opposite,
                       mad_z, iqr_deviation, out_of_range,
                       CASE WHEN peer_reference LIKE 'industry:%' AND COALESCE(peer_fallback_reason, '') = ''
                            THEN 'industry_supported' ELSE 'pooled_fallback' END AS reference_population_type,
                       peer_fallback_reason, peer_median, peer_q25, peer_q75, peer_mid_percentile
                FROM statistical_contributions
                WHERE id = ?
                ORDER BY feature ASC
                """,
                [obs_id],
            )
        )
        hist = rows_to_dicts(
            db.execute(
                """
                SELECT history_status, CAST(prior_consecutive AS INTEGER) AS prior_consecutive,
                       CAST(rolling_prior_count AS INTEGER) AS rolling_prior_count,
                       previous_id, prior_cash, repeated_negative_cash, repeat_positive_accruals,
                       consecutive_margin_decline, repeated_top20_annual_tail,
                       margin_drop, cash_drop, efficiency_drop, liquidity_drop,
                       cash_prior_median, cash_below_median, cash_lower_tail,
                       cash_prior_slope, cash_prior_ewma, cash_below_ewma
                FROM historical_indicators
                WHERE id = ? AND basis = ?
                """,
                [obs_id, basis_val],
            )
        )
        alerts = rows_to_dicts(
            db.execute(
                """
                SELECT explanation_id, alert_category, alert_role, queue_type, feature_ids,
                       headline, financial_interpretation, applicable_method,
                       eligibility_status, history_pattern_type, trigger_rule
                FROM financial_alerts
                WHERE id = ? AND basis = ?
                ORDER BY alert_category ASC, explanation_id ASC
                """,
                [obs_id, basis_val],
            )
        )
    detail = rows[0]
    detail["feature_contributions"] = contributions
    detail["historical_context"] = hist[0] if hist else None
    detail["alerts"] = alerts
    return detail


def get_anomaly_models(settings: Settings, observation_id: str, *, basis: str = "standalone") -> dict[str, Any]:
    """Isolation Forest diagnostics and RidgePlus conditional cash output (null when unsupported)."""
    basis_val = _validate_basis(basis)
    obs_id = observation_id.strip()
    with open_readonly_views(
        settings.data_root,
        ("enriched_primary_queue", "isolation_forest_scores", "isolation_forest_diagnostics", "ridge_cash_predictions"),
    ) as db:
        qrow = rows_to_dicts(
            db.execute(
                "SELECT id, symbol, CAST(fy_end_year AS INTEGER) AS fy_end_year, basis, CAST(rank AS INTEGER) AS stat_rank, agreement_20, model_version FROM enriched_primary_queue WHERE id = ? AND basis = ?",
                [obs_id, basis_val],
            )
        )
        if not qrow:
            raise ObservationNotFoundError(f"Scored anomaly '{obs_id}' not found for basis '{basis_val}'.")
        if_row = rows_to_dicts(
            db.execute(
                """
                SELECT if_raw_score, if_anomaly_score, CAST(if_rank AS INTEGER) AS if_rank,
                       CAST(if_tie_count AS INTEGER) AS if_tie_count,
                       if_top_5, if_top_10, if_top_20, if_top_50,
                       if_model_version, if_feature_configuration
                FROM isolation_forest_scores
                WHERE id = ?
                """,
                [obs_id],
            )
        )
        if_diag = rows_to_dicts(
            db.execute(
                """
                SELECT feature, observed_value, training_raw_median,
                       original_anomaly_score, replacement_anomaly_score,
                       median_replacement_impact, diagnostic_only, financial_identity_warning
                FROM isolation_forest_diagnostics
                WHERE id = ?
                ORDER BY median_replacement_impact DESC, feature ASC
                """,
                [obs_id],
            )
        )
        rg_row = rows_to_dicts(
            db.execute(
                """
                SELECT actual_cash_yield, ridge_expected_cash_yield, ridge_cash_residual,
                       ridge_weak_cash_score, CAST(ridge_weak_cash_rank AS INTEGER) AS ridge_weak_cash_rank,
                       ridge_within_training_support, ridge_unsupported_predictors,
                       ridge_prediction_eligible, ridge_eligibility_reason,
                       median_cash_prediction, median_cash_residual, median_weak_cash_score,
                       ridge_model_version, ridge_predictor_configuration, ridge_target
                FROM ridge_cash_predictions
                WHERE id = ?
                """,
                [obs_id],
            )
        )
    ridge = rg_row[0] if rg_row else None
    if ridge and not ridge["ridge_prediction_eligible"]:
        # Explicitly guarantee NULL operational predictions for unsupported rows
        ridge["ridge_expected_cash_yield"] = None
        ridge["ridge_cash_residual"] = None
        ridge["ridge_weak_cash_score"] = None
        ridge["ridge_weak_cash_rank"] = None
    return {
        "id": qrow[0]["id"],
        "symbol": qrow[0]["symbol"],
        "fy_end_year": qrow[0]["fy_end_year"],
        "basis": qrow[0]["basis"],
        "stat_rank": qrow[0]["stat_rank"],
        "agreement_20": qrow[0]["agreement_20"],
        "isolation_forest": {
            "summary": if_row[0] if if_row else None,
            "median_replacement_diagnostics": if_diag,
            "limitation": "Experimental secondary novelty diagnostic; median-replacement shifts are non-causal and may violate financial identities.",
        },
        "ridge_cash": {
            "summary": ridge,
            "limitation": "Conditional retrospective CFO/assets estimate, not a future forecast. Out-of-support extrapolations are withheld as null.",
        },
    }


def get_anomaly_questions(
    settings: Settings,
    observation_id: str,
    *,
    basis: str = "standalone",
) -> dict[str, Any]:
    """Deterministic suggested human investigation questions for an observation."""
    basis_val = _validate_basis(basis)
    obs_id = observation_id.strip()
    with open_readonly_views(settings.data_root, ("observation_summary", "investigation_questions")) as db:
        exists = db.execute(
            "SELECT 1 FROM observation_summary WHERE id = ? AND basis = ?",
            [obs_id, basis_val],
        ).fetchall()
        if not exists:
            raise ObservationNotFoundError(f"Observation '{obs_id}' not found for basis '{basis_val}'.")
        rows = rows_to_dicts(
            db.execute(
                """
                SELECT question_id, explanation_id, alert_category, queue_type,
                       CAST(question_order AS INTEGER) AS question_order,
                       question_text, question_rationale, is_verified_finding
                FROM investigation_questions
                WHERE id = ? AND basis = ?
                ORDER BY alert_category ASC, explanation_id ASC, question_order ASC
                """,
                [obs_id, basis_val],
            )
        )
    return {
        "id": obs_id,
        "basis": basis_val,
        "total_questions": len(rows),
        "note": "Suggested prompts for human review, not established or verified findings.",
        "items": rows,
    }


def get_general_observation_detail(settings: Settings, observation_id: str, *, basis: str = "standalone") -> dict[str, Any]:
    """Status-aware observation detail covering all 1,082 rows (scored, reference-only, withheld)."""
    basis_val = _validate_basis(basis)
    obs_id = observation_id.strip()
    with open_readonly_views(settings.data_root, ("observation_summary", "extended_features")) as db:
        rows = rows_to_dicts(
            db.execute(
                f"""
                SELECT
                    s.id, s.symbol, s.company_name, CAST(s.fy_end_year AS INTEGER) AS fy_end_year,
                    s.basis, s.partition, s.population_status, s.core_eligible, s.core_quality_status,
                    s.withholding_reason, s."Tail", CAST(s.rank AS INTEGER) AS rank,
                    CAST(s.tie_start_rank AS INTEGER) AS tie_start_rank,
                    CAST(s.tie_count AS INTEGER) AS tie_count, s.tie_group_id,
                    s.primary_tail_drivers, s.peer_support_status, s.history_status,
                    CAST(s.prior_consecutive AS INTEGER) AS prior_consecutive,
                    s.if_anomaly_score, CAST(s.if_rank AS INTEGER) AS if_rank, s.if_top_20, s.agreement_20,
                    s.ridge_prediction_eligible, s.ridge_expected_cash_yield, s.ridge_cash_residual,
                    CAST(s.ridge_weak_cash_rank AS INTEGER) AS ridge_weak_cash_rank,
                    s.ridge_eligibility_reason, s.median_cash_prediction,
                    s.receivables_gap_eligible, s.inventory_gap_eligible, s.both_working_capital_gaps_eligible,
                    s.TR_override, CAST(s.alert_count AS INTEGER) AS alert_count, s.alert_categories,
                    CAST(s.explanation_count AS INTEGER) AS explanation_count,
                    CAST(s.question_count AS INTEGER) AS question_count,
                    CAST(s.evidence_link_count AS INTEGER) AS evidence_link_count,
                    s.has_historical_case, s.historical_case_outcome,
                    s.dataset_version, s.scoring_version, s.model_version, s.explanation_rule_version,
                    {_feature_select_sql('ef')}
                FROM observation_summary s
                INNER JOIN extended_features ef ON ef.id = s.id AND ef.basis = s.basis
                WHERE s.id = ? AND s.basis = ?
                """,
                [obs_id, basis_val],
            )
        )
    if not rows:
        raise ObservationNotFoundError(f"Observation '{obs_id}' not found for basis '{basis_val}'.")
    item = rows[0]
    if item["population_status"] != "scored_candidate":
        item["Tail"] = None
        item["rank"] = None
        item["if_rank"] = None
    return {
        **item,
        "collections": {
            "evidence_endpoint": f"/api/v1/observations/{obs_id}/evidence",
            "explanations_endpoint": f"/api/v1/anomalies/{obs_id}/explanations" if item["population_status"] == "scored_candidate" else None,
            "quality_endpoint": f"/api/v1/data-quality/observations/{obs_id}" if item["population_status"] == "quality_withheld" else None,
        },
    }


# ---------------------------------------------------------------------------
# Evidence APIs
# ---------------------------------------------------------------------------

def get_evidence_link_by_id(settings: Settings, evidence_link_id: str) -> dict[str, Any]:
    """Single provenance link detail without exposing local filesystem paths."""
    eid = evidence_link_id.strip()
    with open_readonly_views(settings.data_root, ("observation_evidence_links",)) as db:
        rows = rows_to_dicts(
            db.execute(
                """
                SELECT evidence_link_id, id, symbol, CAST(fy_end_year AS INTEGER) AS fy_end_year,
                       basis, field, CAST(input_year AS INTEGER) AS input_year,
                       linked_features, document_id, all_document_ids, document_title,
                       issuer, source_edition, original_extracted_value, phase0a1_value,
                       corrected_value, selected_calculation_value, financial_units,
                       source_unit_flag, source_unit_declared, correction_ids,
                       correction_version, correction_action, source_url, page_reference,
                       source_availability_status, verification_status,
                       direct_supported, field_verified, field_corrected, unverified_zero,
                       missing_input, bad_field, c3_evidence_results, c3_recalculated,
                       dataset_version, explanation_rule_version
                FROM observation_evidence_links
                WHERE evidence_link_id = ?
                """,
                [eid],
            )
        )
    if not rows:
        raise ObservationNotFoundError(f"Evidence link '{eid}' not found.")
    return rows[0]


# ---------------------------------------------------------------------------
# Data-Quality APIs
# ---------------------------------------------------------------------------

def get_data_quality_summary(settings: Settings) -> dict[str, Any]:
    """Separate quality-centre summary covering the 53 withheld observations and 14 corrections."""
    with open_readonly_views(
        settings.data_root,
        ("quality_review_explanations", "observation_evidence_links", "observation_summary"),
        csv_names=("correction_application",),
    ) as db:
        dv = db.execute("SELECT MIN(dataset_version) FROM observation_summary").fetchall()[0][0]
        q_total = int(db.execute("SELECT COUNT(*) FROM quality_review_explanations").fetchall()[0][0])
        reasons = rows_to_dicts(
            db.execute(
                """
                SELECT token AS reason_code, COUNT(*) AS observations
                FROM (
                    SELECT id, UNNEST(string_split(review_reason_codes, '|')) AS token
                    FROM quality_review_explanations
                    WHERE COALESCE(review_reason_codes, '') <> ''
                )
                GROUP BY token
                ORDER BY observations DESC, token ASC
                """
            )
        )
        features = rows_to_dicts(
            db.execute(
                """
                SELECT token AS feature, COUNT(*) AS observations
                FROM (
                    SELECT id, UNNEST(string_split(withheld_features, '|')) AS token
                    FROM quality_review_explanations
                    WHERE COALESCE(withheld_features, '') <> ''
                )
                GROUP BY token
                ORDER BY observations DESC, token ASC
                """
            )
        )
        corr_by_ver = rows_to_dicts(
            db.execute(
                """
                SELECT version, COUNT(*) AS corrections
                FROM correction_application
                GROUP BY version
                ORDER BY version ASC
                """
            )
        )
        ev_avail = rows_to_dicts(
            db.execute(
                """
                SELECT source_availability_status, COUNT(*) AS links
                FROM observation_evidence_links
                GROUP BY 1
                ORDER BY links DESC, 1 ASC
                """
            )
        )
    return {
        "population_scope": "1,082-row standalone application panel (separate from broader Phase 1A source corpus).",
        "dataset_version": str(dv or ""),
        "quality_withheld_observations": q_total,
        "anomaly_ranks_assigned": 0,
        "note": "Withholding reflects an eligibility or evidence restriction, not necessarily a confirmed extraction error.",
        "by_reason_code": reasons,
        "by_withheld_feature": features,
        "corrections_by_version": corr_by_ver,
        "evidence_availability": ev_avail,
    }


def get_quality_observation_detail(settings: Settings, observation_id: str, *, basis: str = "standalone") -> dict[str, Any]:
    """Detailed quality-review record for a withheld observation (anomaly_rank always null)."""
    basis_val = _validate_basis(basis)
    obs_id = observation_id.strip()
    with open_readonly_views(settings.data_root, ("quality_review_explanations",)) as db:
        rows = rows_to_dicts(
            db.execute(
                """
                SELECT explanation_id, id, symbol, CAST(fy_end_year AS INTEGER) AS fy_end_year,
                       basis, queue_type, CAST(anomaly_rank AS INTEGER) AS anomaly_rank,
                       withholding_reason, review_reason_codes, review_reason_descriptions,
                       withheld_features, missing_or_nonfinite_features,
                       missing_source_fields, restricted_source_fields,
                       invalid_period_fields, unverified_zero_fields,
                       review_scope, later_flag, phase0b_pat_change, tr_override,
                       correction_ids, supporting_evidence_ids, evidence_url,
                       feature_restriction_details_json, headline, financial_interpretation,
                       limitations, core_quality_status, dataset_version, explanation_rule_version
                FROM quality_review_explanations
                WHERE id = ? AND basis = ?
                """,
                [obs_id, basis_val],
            )
        )
    if not rows:
        raise ObservationNotFoundError(f"Quality-withheld observation '{obs_id}' not found.")
    rec = rows[0]
    raw_json = rec.pop("feature_restriction_details_json", "[]")
    try:
        rec["feature_restriction_details"] = json.loads(raw_json) if raw_json else []
    except json.JSONDecodeError:
        rec["feature_restriction_details"] = []
    rec["anomaly_rank"] = None
    return rec


def list_corrections(settings: Settings) -> dict[str, Any]:
    """Versioned correction ledger records (0A.1, PAT_v1, C3_TR_v1)."""
    with open_readonly_views(settings.data_root, (), csv_names=("correction_application",)) as db:
        rows = rows_to_dicts(
            db.execute(
                """
                SELECT symbol, basis, CAST(fy_end_year AS INTEGER) AS fy_end_year,
                       field, correction_id, version, original_value, corrected_value,
                       action, evidence_key, evidence_url, evidence_page, source_edition, reason
                FROM correction_application
                ORDER BY version ASC, symbol ASC, fy_end_year ASC, field ASC
                """
            )
        )
    return {
        "total_corrections": len(rows),
        "note": "C3_TR_v1 Astra Microwave receivables overrides remain held outside the approved trade-receivables screen.",
        "items": rows,
    }


# ---------------------------------------------------------------------------
# Historical Case Library APIs
# ---------------------------------------------------------------------------

def get_historical_case_by_id(settings: Settings, case_id: str) -> dict[str, Any]:
    cid = case_id.strip()
    with open_readonly_views(settings.data_root, ("historical_case_investigations",)) as db:
        rows = rows_to_dicts(
            db.execute(
                """
                SELECT case_id, id, symbol, company_name, CAST(fy_end_year AS INTEGER) AS fy_end_year,
                       basis, case_source_phase, selection_reason, context_label,
                       outcome_classification, outcome_category, finding_summary, limitations,
                       original_questions, source_document_keys, source_url, source_pages,
                       source_strength, source_availability, review_state,
                       in_application_panel, application_population_status,
                       automatic_new_investigation, source_artifact,
                       dataset_version, explanation_rule_version
                FROM historical_case_investigations
                WHERE case_id = ?
                """,
                [cid],
            )
        )
    if not rows:
        raise ObservationNotFoundError(f"Historical case '{cid}' not found.")
    return rows[0]


# ---------------------------------------------------------------------------
# Research & Evaluation APIs
# ---------------------------------------------------------------------------

def get_research_summary(settings: Settings) -> dict[str, Any]:
    """Archived research design, application cash evaluation, and agreement summary."""
    with open_readonly_views(
        settings.data_root,
        ("historical_feature_configurations",),
        csv_names=("application_cash_evaluation", "model_agreement_summary"),
    ) as db:
        cash_eval = rows_to_dicts(db.execute("SELECT * FROM application_cash_evaluation ORDER BY partition ASC, model ASC"))
        agreement = rows_to_dicts(db.execute("SELECT * FROM model_agreement_summary ORDER BY budget ASC"))
        configs = rows_to_dicts(
            db.execute(
                """
                SELECT config, included, excluded, reason,
                       CAST(n AS INTEGER) AS n, CAST(firms AS INTEGER) AS firms,
                       CAST(missing_rows AS INTEGER) AS missing_rows,
                       CAST(screened AS INTEGER) AS screened,
                       version, limitations
                FROM historical_feature_configurations
                ORDER BY config ASC
                """
            )
        )
    return {
        "evaluation_disclaimer": (
            "Synthetic anomaly-detection metrics reflect archived controlled injection research only; "
            "the system has not been evaluated against confirmed real-world fraud labels."
        ),
        "split_methodology": {
            "reference_period": "FY2018-FY2022 (412 frozen core-eligible standalone observations)",
            "validation_period": "FY2023 (126 scored observations)",
            "historical_test_period": "FY2024-FY2026 (491 scored observations)",
            "point_in_time_claim": False,
        },
        "application_cash_evaluation": cash_eval,
        "model_agreement_summary": agreement,
        "feature_configurations": configs,
    }


def get_research_models(
    settings: Settings,
    *,
    design: str | None = None,
    config: str | None = None,
    part: str | None = None,
) -> dict[str, Any]:
    """Approved model roles plus archived regression metrics (RidgePlus vs median vs Huber)."""
    where_clauses = ["1=1"]
    params: list[Any] = []
    if design and design.strip():
        where_clauses.append("design = ?")
        params.append(design.strip())
    if config and config.strip():
        where_clauses.append("config = ?")
        params.append(config.strip())
    if part and part.strip():
        where_clauses.append("part = ?")
        params.append(part.strip())
    where_sql = " AND ".join(where_clauses)

    with open_readonly_views(
        settings.data_root,
        ("historical_regression_metrics",),
        csv_names=("final_model_roles",),
    ) as db:
        roles = rows_to_dicts(db.execute("SELECT component, role, decision FROM final_model_roles"))
        reg = rows_to_dicts(
            db.execute(
                f"""
                SELECT design, config, part, model, family, target, predictors,
                       mae, rmse, r2, p05, median, p95, evaluation_kind
                FROM historical_regression_metrics
                WHERE {where_sql}
                ORDER BY design ASC, config ASC, part ASC, model ASC
                """,
                params,
            )
        )
    return {
        "model_roles": roles,
        "historical_regression_metrics": reg,
        "note": "LOF, One-Class SVM, PCA, and working-capital Huber estimators are archived research context only and are not active operational models.",
    }


def get_research_experiments(
    settings: Settings,
    *,
    design: str | None = None,
    config: str | None = None,
    part: str | None = None,
    model: str | None = None,
    family: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> dict[str, Any]:
    """Paginated archived synthetic injection benchmark comparisons (AP, AUC, F1, budgets)."""
    page, page_size, offset = _validate_pagination(page, page_size, settings.max_page_size)
    where_clauses = ["1=1"]
    params: list[Any] = []
    for col, val in (("design", design), ("config", config), ("part", part), ("model", model), ("family", family)):
        if val and val.strip():
            where_clauses.append(f"{col} = ?")
            params.append(val.strip())
    where_sql = " AND ".join(where_clauses)
    with open_readonly_views(settings.data_root, ("historical_model_comparison",)) as db:
        total = int(
            db.execute(f"SELECT COUNT(*) FROM historical_model_comparison WHERE {where_sql}", params).fetchall()[0][0]
        )
        items = rows_to_dicts(
            db.execute(
                f"""
                SELECT design, config, part, model, family,
                       CAST(n AS INTEGER) AS n, ap, auc, f1,
                       p5, r5, p10, r10, p20, r20, p50, r50,
                       evaluation_kind, research_version
                FROM historical_model_comparison
                WHERE {where_sql}
                ORDER BY design ASC, config ASC, part ASC, ap DESC NULLS LAST, model ASC
                LIMIT ? OFFSET ?
                """,
                [*params, page_size, offset],
            )
        )
    return {
        "evaluation_type": "archived_synthetic_injection_experiments",
        "disclaimer": "Not real-world fraud detection accuracy. Metrics compare models against injected anomalies on archived historical splits.",
        "items": items,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total_items": total,
            "total_pages": compute_total_pages(total, page_size),
        },
    }


def get_research_limitations(settings: Settings) -> dict[str, Any]:
    """Documented prototype limitations and deferred/unsupported features."""
    with open_readonly_views(
        settings.data_root,
        (),
        csv_names=("remaining_limitations", "unsupported_features"),
    ) as db:
        limitations = rows_to_dicts(db.execute("SELECT limitation, consequence, next_control FROM remaining_limitations"))
        unsupported = rows_to_dicts(
            db.execute(
                "SELECT feature, current_fields_checked, computed, required_evidence, decision, reason FROM unsupported_features"
            )
        )
    return {
        "remaining_limitations": limitations,
        "unsupported_features": unsupported,
    }
