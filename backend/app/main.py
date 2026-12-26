"""FastAPI application factory with foundational health, readiness, and metadata endpoints."""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from analytics.explanations.rules import ALERT_CATEGORIES

from .config import (
    API_PREFIX,
    APPLICATION_LIMITATIONS,
    APP_TITLE,
    APP_VERSION,
    SUPPORTED_BASES,
    Settings,
    load_settings,
)
from .database import ReadinessState, validate_analytical_data
from .errors import DataNotReadyError, register_exception_handlers
from .investigations.database import init_database
from .investigations.routes import router as investigations_router
from .queries import REVIEW_BUDGETS
from .routes import router as analytics_router
from .schemas import HealthResponse, MetadataResponse, PopulationSummary, ReadinessResponse


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create the ForensIQ modular-monolith FastAPI application."""
    cfg = settings or load_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.settings = cfg
        init_database(cfg.resolved_sqlite_path)
        application.state.readiness = validate_analytical_data(cfg)
        yield

    application = FastAPI(
        title=APP_TITLE,
        version=APP_VERSION,
        description=(
            "Educational, explainable financial anomaly investigation API serving frozen, "
            "read-only analytical outputs for standalone non-financial Indian issuers. "
            "Does not claim fraud, default, credit-risk probabilities, or causality."
        ),
        lifespan=lifespan,
    )
    application.state.settings = cfg
    application.state.readiness = ReadinessState(ready=False, issues=("Startup validation has not completed.",))

    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )
    register_exception_handlers(application)
    application.include_router(analytics_router)
    application.include_router(investigations_router)

    @application.get(f"{API_PREFIX}/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse:
        return HealthResponse(api_version=APP_VERSION)

    @application.get(f"{API_PREFIX}/ready", response_model=ReadinessResponse, tags=["system"])
    def ready(request: Request) -> JSONResponse:
        state: ReadinessState = request.app.state.readiness
        payload = ReadinessResponse(
            status="ready" if state.ready else "not_ready",
            ready=state.ready,
            dataset_version=state.dataset_version,
            explanation_rule_version=state.explanation_rule_version,
            checked_tables=state.checked_tables,
            issues=list(state.issues),
        )
        return JSONResponse(status_code=200 if state.ready else 503, content=payload.model_dump())

    @application.get(f"{API_PREFIX}/metadata", response_model=MetadataResponse, tags=["system"])
    def metadata(request: Request) -> MetadataResponse:
        state: ReadinessState = request.app.state.readiness
        if not state.ready:
            raise DataNotReadyError(
                "Analytical metadata is unavailable because required local outputs failed validation."
            )
        return MetadataResponse(
            service="forensiq-india-backend",
            api_version=APP_VERSION,
            reporting_basis=list(SUPPORTED_BASES),
            dataset_version=state.dataset_version or "",
            reference_id=state.reference_id or "",
            scoring_version=state.scoring_version or "",
            model_version=state.model_version or "",
            explanation_rule_version=state.explanation_rule_version or "",
            available_fiscal_years=list(state.available_fiscal_years),
            alert_categories=list(ALERT_CATEGORIES),
            review_budgets=list(REVIEW_BUDGETS),
            populations=PopulationSummary(**state.populations),
            limitations=list(APPLICATION_LIMITATIONS),
        )

    return application


app = create_app()
