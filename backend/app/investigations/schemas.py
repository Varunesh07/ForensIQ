"""Pydantic contracts for the single-user SQLite investigation workspace."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

InvestigationType = Literal["financial_anomaly", "quality_review"]
ReviewStatus = Literal["open", "in_review", "closed"]
ReviewDisposition = Literal[
    "unusual_financial_behaviour",
    "explained_exceptional_event",
    "data_quality_or_scope_issue",
    "further_investigation_required",
    "inconclusive",
]


def _strip_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


class InvestigationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    observation_id: str = Field(min_length=1, max_length=64)
    investigation_type: InvestigationType = "financial_anomaly"
    title: str | None = Field(default=None, max_length=200)
    analyst_summary: str | None = Field(default=None, max_length=4000)

    @field_validator("observation_id")
    @classmethod
    def _clean_obs_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("observation_id must not be blank.")
        return cleaned

    @field_validator("title", "analyst_summary")
    @classmethod
    def _clean_optional(cls, value: str | None) -> str | None:
        return _strip_optional(value)


class InvestigationUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_status: ReviewStatus | None = None
    review_disposition: ReviewDisposition | None = None
    title: str | None = Field(default=None, max_length=200)
    analyst_summary: str | None = Field(default=None, max_length=4000)

    @field_validator("title", "analyst_summary")
    @classmethod
    def _clean_optional(cls, value: str | None) -> str | None:
        return _strip_optional(value)


class NoteCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=5000)

    @field_validator("content")
    @classmethod
    def _non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Note content must not be empty or whitespace only.")
        return cleaned


class NoteUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=5000)

    @field_validator("content")
    @classmethod
    def _non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Note content must not be empty or whitespace only.")
        return cleaned


class InvestigationRecord(BaseModel):
    investigation_id: str
    observation_id: str
    investigation_type: InvestigationType
    review_status: ReviewStatus
    review_disposition: ReviewDisposition | None = None
    title: str | None = None
    analyst_summary: str | None = None
    dataset_version: str
    is_archived: bool
    created_at: str
    updated_at: str
    note_count: int = 0
    is_user_authored_state: bool = True


class InvestigationDetailResponse(InvestigationRecord):
    analytical_context_available: bool
    dataset_version_matches_current: bool
    stale_reason: str | None = None
    analytical_context: dict[str, Any] | None = None


class NoteRecord(BaseModel):
    note_id: str
    investigation_id: str
    content: str
    created_at: str
    updated_at: str
    is_verified_evidence: bool = False


class ActivityRecord(BaseModel):
    activity_id: int
    investigation_id: str
    action_type: str
    previous_state: str | None = None
    new_state: str | None = None
    created_at: str
