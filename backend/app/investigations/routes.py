"""FastAPI routes for the SQLite investigation workspace, notes, and activity history."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query, Request

from ..config import API_PREFIX, Settings
from ..database import ReadinessState
from ..errors import DataNotReadyError
from .queries import (
    archive_investigation,
    create_investigation,
    create_note,
    delete_note,
    get_investigation_detail,
    list_activity,
    list_investigations,
    list_notes,
    update_investigation,
    update_note,
)
from .schemas import (
    ActivityRecord,
    InvestigationCreateRequest,
    InvestigationDetailResponse,
    InvestigationRecord,
    InvestigationType,
    InvestigationUpdateRequest,
    NoteCreateRequest,
    NoteRecord,
    NoteUpdateRequest,
    ReviewDisposition,
    ReviewStatus,
)

router = APIRouter(prefix=f"{API_PREFIX}/investigations", tags=["investigations"])


def _ready_settings(request: Request) -> Settings:
    state: ReadinessState = request.app.state.readiness
    if not state.ready:
        raise DataNotReadyError("Analytical outputs are not ready for investigation operations.")
    return request.app.state.settings


@router.post("", response_model=InvestigationRecord, status_code=201)
def create_investigation_route(request: Request, body: InvestigationCreateRequest) -> InvestigationRecord:
    """Create a financial_anomaly (scored) or quality_review (withheld) investigation."""
    return create_investigation(_ready_settings(request), body)


@router.get("")
def list_investigations_route(
    request: Request,
    review_status: ReviewStatus | None = Query(default=None),
    review_disposition: ReviewDisposition | None = Query(default=None),
    investigation_type: InvestigationType | None = Query(default=None),
    observation_id: str | None = Query(default=None),
    include_archived: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
) -> dict[str, Any]:
    """List persisted investigations with optional status/disposition filtering."""
    return list_investigations(
        request.app.state.settings,
        review_status=review_status,
        review_disposition=review_disposition,
        investigation_type=investigation_type,
        observation_id=observation_id,
        include_archived=include_archived,
        page=page,
        page_size=page_size,
    )


@router.get("/{investigation_id}", response_model=InvestigationDetailResponse)
def get_investigation_route(request: Request, investigation_id: str) -> InvestigationDetailResponse:
    """Retrieve investigation state joined with live read-only DuckDB analytical context."""
    return get_investigation_detail(_ready_settings(request), investigation_id)


@router.patch("/{investigation_id}", response_model=InvestigationRecord)
def update_investigation_route(
    request: Request,
    investigation_id: str,
    body: InvestigationUpdateRequest,
) -> InvestigationRecord:
    """Update review status, disposition, title, or analyst summary."""
    return update_investigation(request.app.state.settings, investigation_id, body)


@router.delete("/{investigation_id}", response_model=InvestigationRecord)
def archive_investigation_route(request: Request, investigation_id: str) -> InvestigationRecord:
    """Soft-archive an investigation to preserve its activity history."""
    return archive_investigation(request.app.state.settings, investigation_id)


@router.get("/{investigation_id}/notes", response_model=list[NoteRecord])
def list_notes_route(request: Request, investigation_id: str) -> list[NoteRecord]:
    """List plain-text analyst notes belonging to an investigation."""
    return list_notes(request.app.state.settings, investigation_id)


@router.post("/{investigation_id}/notes", response_model=NoteRecord, status_code=201)
def create_note_route(request: Request, investigation_id: str, body: NoteCreateRequest) -> NoteRecord:
    """Add a plain-text analyst note (not verified financial evidence)."""
    return create_note(request.app.state.settings, investigation_id, body)


@router.patch("/{investigation_id}/notes/{note_id}", response_model=NoteRecord)
def update_note_route(
    request: Request,
    investigation_id: str,
    note_id: str,
    body: NoteUpdateRequest,
) -> NoteRecord:
    """Edit an existing note scoped strictly to its owning investigation."""
    return update_note(request.app.state.settings, investigation_id, note_id, body)


@router.delete("/{investigation_id}/notes/{note_id}")
def delete_note_route(request: Request, investigation_id: str, note_id: str) -> dict[str, Any]:
    """Delete a note scoped strictly to its owning investigation."""
    return delete_note(request.app.state.settings, investigation_id, note_id)


@router.get("/{investigation_id}/activity", response_model=list[ActivityRecord])
def list_activity_route(request: Request, investigation_id: str) -> list[ActivityRecord]:
    """Read-only chronological activity history for an investigation."""
    return list_activity(request.app.state.settings, investigation_id)
