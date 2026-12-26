"""Thin read-only FastAPI routers for all Phase 2B analytical endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query, Request

from .config import API_PREFIX, Settings
from .database import ReadinessState
from .errors import DataNotReadyError
from .queries import (
    get_observation_evidence_links,
    get_observation_explanations,
    list_historical_cases,
    list_quality_withheld,
)
from .queries_analytics import (
    get_anomaly_detail,
    get_anomaly_models,
    get_anomaly_questions,
    get_company_detail,
    get_company_financial_history,
    get_company_observations,
    get_company_peers,
    get_data_quality_summary,
    get_evidence_link_by_id,
    get_general_observation_detail,
    get_historical_case_by_id,
    get_overview,
    get_overview_distributions,
    get_overview_trends,
    get_quality_observation_detail,
    get_research_experiments,
    get_research_limitations,
    get_research_models,
    get_research_summary,
    list_companies_filtered,
    list_corrections,
    query_anomalies,
)

router = APIRouter(prefix=API_PREFIX)


def _ready_settings(request: Request) -> Settings:
    state: ReadinessState = request.app.state.readiness
    if not state.ready:
        raise DataNotReadyError("Analytical outputs are not ready or failed validation.")
    return request.app.state.settings


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------

@router.get("/overview", tags=["overview"])
def overview(request: Request) -> dict[str, Any]:
    """Dataset, population, feature, alert, peer, model, and provenance overview."""
    return get_overview(_ready_settings(request))


@router.get("/overview/trends", tags=["overview"])
def overview_trends(request: Request) -> dict[str, Any]:
    """Annual fiscal-year coverage and alert trend summary (FY2018-FY2026)."""
    return get_overview_trends(_ready_settings(request))


@router.get("/overview/distributions", tags=["overview"])
def overview_distributions(request: Request) -> dict[str, Any]:
    """Primary empirical-tail histogram, peer support, agreement, and alert distributions."""
    return get_overview_distributions(_ready_settings(request))


# ---------------------------------------------------------------------------
# Company Explorer
# ---------------------------------------------------------------------------

@router.get("/companies", tags=["companies"])
def companies(
    request: Request,
    search: str | None = Query(default=None, description="Case-insensitive symbol or company name substring"),
    fy_end_year: int | None = Query(default=None, ge=2018, le=2026),
    core_eligible: bool | None = Query(default=None),
    population_status: str | None = Query(default=None),
    basis: str = Query(default="standalone"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    sort_by: str = Query(default="symbol"),
    sort_dir: str = Query(default="asc"),
) -> dict[str, Any]:
    """List and search companies aggregated from the standalone application panel."""
    return list_companies_filtered(
        _ready_settings(request),
        search=search,
        fy_end_year=fy_end_year,
        core_eligible=core_eligible,
        population_status=population_status,
        basis=basis,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )


@router.get("/companies/{company_id}", tags=["companies"])
def company_detail(
    request: Request,
    company_id: str,
    basis: str = Query(default="standalone"),
) -> dict[str, Any]:
    """Company catalog metadata, available fiscal years, and population breakdown."""
    return get_company_detail(_ready_settings(request), company_id, basis=basis)


@router.get("/companies/{company_id}/history", tags=["companies"])
def company_history(
    request: Request,
    company_id: str,
    basis: str = Query(default="standalone"),
) -> dict[str, Any]:
    """Chronological standalone financial ratios and historical flags (no interpolation)."""
    return get_company_financial_history(_ready_settings(request), company_id, basis=basis)


@router.get("/companies/{company_id}/observations", tags=["companies"])
def company_observations(
    request: Request,
    company_id: str,
    fy_end_year: int | None = Query(default=None, ge=2018, le=2026),
    core_eligible: bool | None = Query(default=None),
    population_status: str | None = Query(default=None),
    basis: str = Query(default="standalone"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
) -> dict[str, Any]:
    """Paginated observations for a single company."""
    return get_company_observations(
        _ready_settings(request),
        company_id,
        fy_end_year=fy_end_year,
        core_eligible=core_eligible,
        population_status=population_status,
        basis=basis,
        page=page,
        page_size=page_size,
    )


@router.get("/companies/{company_id}/peers", tags=["companies"])
def company_peers(
    request: Request,
    company_id: str,
    fy_end_year: int | None = Query(default=None, ge=2018, le=2026),
    basis: str = Query(default="standalone"),
) -> dict[str, Any]:
    """Supported industry or explicitly labelled pooled fallback comparisons."""
    return get_company_peers(_ready_settings(request), company_id, fy_end_year=fy_end_year, basis=basis)


# ---------------------------------------------------------------------------
# Anomaly Intelligence
# ---------------------------------------------------------------------------

@router.get("/anomalies", tags=["anomalies"])
def anomalies(
    request: Request,
    budget: int | None = Query(default=None, description="Review budget: 5, 10, 20, or 50"),
    fy_end_year: int | None = Query(default=None, ge=2018, le=2026),
    partition: str | None = Query(default=None),
    symbol: str | None = Query(default=None),
    alert_category: str | None = Query(default=None),
    peer_support_status: str | None = Query(default=None),
    agreement_20: str | None = Query(default=None),
    history_status: str | None = Query(default=None),
    basis: str = Query(default="standalone"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    sort_by: str = Query(default="rank"),
    sort_dir: str = Query(default="asc"),
) -> dict[str, Any]:
    """Primary empirical-tail investigation queue preserving global rank and tie groups."""
    return query_anomalies(
        _ready_settings(request),
        budget=budget,
        fy_end_year=fy_end_year,
        partition=partition,
        symbol=symbol,
        alert_category=alert_category,
        peer_support_status=peer_support_status,
        agreement_20=agreement_20,
        history_status=history_status,
        basis=basis,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )


@router.get("/anomalies/{observation_id}", tags=["anomalies"])
def anomaly_detail(
    request: Request,
    observation_id: str,
    basis: str = Query(default="standalone"),
) -> dict[str, Any]:
    """Detailed view for a scored investigation candidate."""
    return get_anomaly_detail(_ready_settings(request), observation_id, basis=basis)


@router.get("/anomalies/{observation_id}/explanations", tags=["anomalies"])
def anomaly_explanations(
    request: Request,
    observation_id: str,
    explanation_type: str | None = Query(default=None),
    alert_category: str | None = Query(default=None),
    basis: str = Query(default="standalone"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    """Paginated structured financial and statistical explanations for an observation."""
    return get_observation_explanations(
        _ready_settings(request),
        observation_id,
        explanation_type=explanation_type,
        alert_category=alert_category,
        basis=basis,
        page=page,
        page_size=page_size,
    ).model_dump()


@router.get("/anomalies/{observation_id}/models", tags=["anomalies"])
def anomaly_models(
    request: Request,
    observation_id: str,
    basis: str = Query(default="standalone"),
) -> dict[str, Any]:
    """Isolation Forest median-replacement diagnostics and RidgePlus conditional cash output."""
    return get_anomaly_models(_ready_settings(request), observation_id, basis=basis)


@router.get("/anomalies/{observation_id}/questions", tags=["anomalies"])
def anomaly_questions(
    request: Request,
    observation_id: str,
    basis: str = Query(default="standalone"),
) -> dict[str, Any]:
    """Deterministic suggested human investigation questions (not verified findings)."""
    return get_anomaly_questions(_ready_settings(request), observation_id, basis=basis)


# ---------------------------------------------------------------------------
# General Observation & Evidence
# ---------------------------------------------------------------------------

@router.get("/observations/{observation_id}", tags=["observations"])
def observation_detail(
    request: Request,
    observation_id: str,
    basis: str = Query(default="standalone"),
) -> dict[str, Any]:
    """Status-aware detail for any observation (scored, reference-only, or quality-withheld)."""
    return get_general_observation_detail(_ready_settings(request), observation_id, basis=basis)


@router.get("/observations/{observation_id}/evidence", tags=["evidence"])
def observation_evidence(
    request: Request,
    observation_id: str,
    corrected_only: bool = Query(default=False),
    basis: str = Query(default="standalone"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    """Paginated source-field provenance and document links for an observation."""
    return get_observation_evidence_links(
        _ready_settings(request),
        observation_id,
        corrected_only=corrected_only,
        basis=basis,
        page=page,
        page_size=page_size,
    ).model_dump()


@router.get("/evidence/{evidence_link_id}", tags=["evidence"])
def evidence_detail(request: Request, evidence_link_id: str) -> dict[str, Any]:
    """Single source provenance record detail (no local filesystem paths)."""
    return get_evidence_link_by_id(_ready_settings(request), evidence_link_id)


# ---------------------------------------------------------------------------
# Data-Quality Centre
# ---------------------------------------------------------------------------

@router.get("/data-quality", tags=["data-quality"])
def data_quality_summary(request: Request) -> dict[str, Any]:
    """Separate quality-centre summary for the 53 withheld rows and versioned corrections."""
    return get_data_quality_summary(_ready_settings(request))


@router.get("/data-quality/observations", tags=["data-quality"])
def data_quality_observations(
    request: Request,
    symbol: str | None = Query(default=None),
    reason: str | None = Query(default=None),
    fy_end_year: int | None = Query(default=None, ge=2018, le=2026),
    basis: str = Query(default="standalone"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    sort_by: str = Query(default="id"),
    sort_dir: str = Query(default="asc"),
) -> dict[str, Any]:
    """Paginated list of unranked quality-withheld observations."""
    return list_quality_withheld(
        _ready_settings(request),
        symbol=symbol,
        reason=reason,
        fy_end_year=fy_end_year,
        basis=basis,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_dir=sort_dir,
    ).model_dump()


@router.get("/data-quality/observations/{observation_id}", tags=["data-quality"])
def data_quality_observation_detail(
    request: Request,
    observation_id: str,
    basis: str = Query(default="standalone"),
) -> dict[str, Any]:
    """Detailed eligibility restrictions for a quality-withheld observation."""
    return get_quality_observation_detail(_ready_settings(request), observation_id, basis=basis)


@router.get("/data-quality/corrections", tags=["data-quality"])
def data_quality_corrections(request: Request) -> dict[str, Any]:
    """Versioned correction ledger records (0A.1, PAT_v1, C3_TR_v1)."""
    return list_corrections(_ready_settings(request))


# ---------------------------------------------------------------------------
# Historical Case Library
# ---------------------------------------------------------------------------

@router.get("/cases", tags=["cases"])
def cases(
    request: Request,
    symbol: str | None = Query(default=None),
    outcome_category: str | None = Query(default=None),
    in_panel_only: bool = Query(default=False),
    case_source_phase: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    """Authoritative archived historical case investigations (27 records)."""
    return list_historical_cases(
        _ready_settings(request),
        symbol=symbol,
        outcome_category=outcome_category,
        in_panel_only=in_panel_only,
        case_source_phase=case_source_phase,
        page=page,
        page_size=page_size,
    ).model_dump()


@router.get("/cases/{case_id}", tags=["cases"])
def case_detail(request: Request, case_id: str) -> dict[str, Any]:
    """Single authoritative historical case detail."""
    return get_historical_case_by_id(_ready_settings(request), case_id)


# ---------------------------------------------------------------------------
# Research & Evaluation
# ---------------------------------------------------------------------------

@router.get("/research/summary", tags=["research"])
def research_summary(request: Request) -> dict[str, Any]:
    """Split methodology, application cash evaluation, agreement summary, and feature configs."""
    return get_research_summary(_ready_settings(request))


@router.get("/research/models", tags=["research"])
def research_models(
    request: Request,
    design: str | None = Query(default=None),
    config: str | None = Query(default=None),
    part: str | None = Query(default=None),
) -> dict[str, Any]:
    """Approved model roles and archived regression evaluation metrics."""
    return get_research_models(_ready_settings(request), design=design, config=config, part=part)


@router.get("/research/experiments", tags=["research"])
def research_experiments(
    request: Request,
    design: str | None = Query(default=None),
    config: str | None = Query(default=None),
    part: str | None = Query(default=None),
    model: str | None = Query(default=None),
    family: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    """Archived synthetic injection experiment comparisons (not real-world fraud accuracy)."""
    return get_research_experiments(
        _ready_settings(request),
        design=design,
        config=config,
        part=part,
        model=model,
        family=family,
        page=page,
        page_size=page_size,
    )


@router.get("/research/limitations", tags=["research"])
def research_limitations(request: Request) -> dict[str, Any]:
    """Documented prototype limitations and deferred/unsupported financial features."""
    return get_research_limitations(_ready_settings(request))
