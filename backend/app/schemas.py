"""Concise Pydantic response and pagination contracts (JSON-safe, no NaN/Infinity)."""
from __future__ import annotations

import math
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


def sanitize_value(value: Any) -> Any:
    """Convert non-finite floats (NaN, Inf, -Inf) to None for strict JSON compliance."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: sanitize_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize_value(v) for v in value]
    return value


class PaginationMeta(BaseModel):
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total_items: int = Field(ge=0)
    total_pages: int = Field(ge=0)


class PaginatedResult(BaseModel, Generic[T]):
    items: list[T]
    pagination: PaginationMeta
    filters: dict[str, Any] = Field(default_factory=dict)
    dataset_version: str


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "forensiq-india-backend"
    api_version: str


class ReadinessResponse(BaseModel):
    status: str
    ready: bool
    dataset_version: str | None = None
    explanation_rule_version: str | None = None
    checked_tables: int = 0
    issues: list[str] = Field(default_factory=list)


class PopulationSummary(BaseModel):
    extended_observations: int
    companies: int
    core_eligible_observations: int
    reference_only_observations: int
    scored_observations: int
    quality_withheld_observations: int
    isolation_forest_scores: int
    ridge_supported_predictions: int
    ridge_unsupported_predictions: int
    receivables_gap_eligible: int
    inventory_gap_eligible: int
    both_wc_gaps_eligible: int
    both_wc_gaps_core_eligible: int
    historical_case_investigations: int


class MetadataResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service: str
    api_version: str
    reporting_basis: list[str]
    dataset_version: str
    reference_id: str
    scoring_version: str
    model_version: str
    explanation_rule_version: str
    available_fiscal_years: list[int]
    alert_categories: list[str]
    review_budgets: list[int]
    populations: PopulationSummary
    limitations: list[str]


class CompanySummary(BaseModel):
    symbol: str
    company_name: str
    basis: str
    observation_count: int
    first_fy: int
    last_fy: int
    scored_count: int
    quality_withheld_count: int
    best_rank: int | None = None
    has_historical_case: bool


class ObservationSummaryItem(BaseModel):
    id: str
    symbol: str
    company_name: str
    fy_end_year: int
    basis: str
    partition: str
    population_status: str
    core_eligible: bool
    core_quality_status: str
    withholding_reason: str
    Tail: float | None = None
    rank: int | None = None
    tie_start_rank: int | None = None
    tie_count: int | None = None
    tie_group_id: str
    primary_tail_drivers: str
    peer_support_status: str
    history_status: str
    prior_consecutive: int | None = None
    if_anomaly_score: float | None = None
    if_rank: int | None = None
    if_top_20: bool
    agreement_20: str
    ridge_prediction_eligible: bool
    ridge_expected_cash_yield: float | None = None
    ridge_cash_residual: float | None = None
    ridge_weak_cash_rank: int | None = None
    ridge_eligibility_reason: str
    median_cash_prediction: float | None = None
    receivables_gap_eligible: bool
    inventory_gap_eligible: bool
    both_working_capital_gaps_eligible: bool
    TR_override: bool
    alert_count: int
    alert_categories: str
    explanation_count: int
    question_count: int
    evidence_link_count: int
    has_historical_case: bool
    historical_case_outcome: str
    dataset_version: str
    scoring_version: str
    model_version: str
    explanation_rule_version: str


class PrimaryQueueItem(BaseModel):
    id: str
    symbol: str
    company_name: str
    fy_end_year: int
    basis: str
    partition: str
    Tail: float
    rank: int
    tie_start_rank: int
    tie_count: int
    tie_group_id: str
    is_tied: bool
    top_5: bool
    top_10: bool
    top_20: bool
    top_50: bool
    primary_tail_drivers: str
    headline_summary: str
    tie_explanation: str
    peer_support_status: str
    history_status: str
    if_anomaly_score: float | None = None
    if_rank: int | None = None
    if_top_20: bool
    agreement_20: str
    ridge_prediction_eligible: bool
    actual_cash_yield: float | None = None
    ridge_expected_cash_yield: float | None = None
    ridge_cash_residual: float | None = None
    ridge_weak_cash_rank: int | None = None
    ridge_eligibility_reason: str
    median_cash_prediction: float | None = None
    cash_summary: str
    receivables_gap_eligible: bool
    inventory_gap_eligible: bool
    both_working_capital_gaps_eligible: bool
    alert_count: int
    alert_categories: str
    question_count: int
    evidence_link_count: int
    has_historical_case: bool
    historical_case_outcome: str
    dataset_version: str
    explanation_rule_version: str


class ExplanationItem(BaseModel):
    explanation_id: str
    id: str
    symbol: str
    fy_end_year: int
    basis: str
    alert_category: str
    explanation_type: str
    feature_ids: str
    observed_value: float | None = None
    reference_value: float | None = None
    numerical_deviation: float | None = None
    units: str
    is_primary_tail_driver: bool
    direction: str
    headline: str
    financial_interpretation: str
    supporting_evidence_ids: str
    reference_population_type: str
    applicable_method: str
    model_version: str
    eligibility_status: str
    limitations: str
    dataset_version: str
    explanation_rule_version: str


class EvidenceLinkItem(BaseModel):
    evidence_link_id: str
    id: str
    symbol: str
    fy_end_year: int
    basis: str
    field: str
    input_year: int
    linked_features: str
    document_id: str
    document_title: str
    source_edition: str
    original_extracted_value: float | None = None
    corrected_value: float | None = None
    selected_calculation_value: float | None = None
    financial_units: str
    source_unit_flag: str
    correction_ids: str
    correction_version: str
    source_url: str
    page_reference: str
    source_availability_status: str
    verification_status: str
    field_corrected: bool
    field_verified: bool
    unverified_zero: bool
    dataset_version: str


class QualityReviewItem(BaseModel):
    explanation_id: str
    id: str
    symbol: str
    fy_end_year: int
    basis: str
    queue_type: str
    anomaly_rank: int | None = None
    withholding_reason: str
    review_reason_codes: str
    review_reason_descriptions: str
    withheld_features: str
    missing_source_fields: str
    restricted_source_fields: str
    invalid_period_fields: str
    unverified_zero_fields: str
    correction_ids: str
    supporting_evidence_ids: str
    evidence_url: str
    headline: str
    financial_interpretation: str
    limitations: str
    dataset_version: str


class HistoricalCaseItem(BaseModel):
    case_id: str
    id: str
    symbol: str
    company_name: str
    fy_end_year: int
    basis: str
    case_source_phase: str
    selection_reason: str
    context_label: str
    outcome_classification: str
    outcome_category: str
    finding_summary: str
    limitations: str
    original_questions: str
    source_document_keys: str
    source_url: str
    source_pages: str
    source_availability: str
    review_state: str
    in_application_panel: bool
    application_population_status: str
    automatic_new_investigation: bool
    dataset_version: str
