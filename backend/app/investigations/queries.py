"""Transactional SQLite investigation CRUD, notes, activity history, and DuckDB context join."""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any

from ..config import Settings
from ..database import compute_total_pages
from ..errors import ConflictError, InvalidQueryError, ObservationNotFoundError
from ..queries import get_observation_by_id, get_observation_evidence_links, get_observation_explanations
from ..queries_analytics import (
    get_anomaly_detail,
    get_anomaly_models,
    get_anomaly_questions,
    get_quality_observation_detail,
)
from .database import open_readonly, open_transaction
from .schemas import (
    ActivityRecord,
    InvestigationCreateRequest,
    InvestigationDetailResponse,
    InvestigationRecord,
    InvestigationUpdateRequest,
    NoteCreateRequest,
    NoteRecord,
    NoteUpdateRequest,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _log_activity(
    conn: sqlite3.Connection,
    investigation_id: str,
    action_type: str,
    previous_state: Any,
    new_state: Any,
    timestamp: str,
) -> None:
    prev_str = json.dumps(previous_state) if previous_state is not None else None
    new_str = json.dumps(new_state) if new_state is not None else None
    conn.execute(
        """
        INSERT INTO investigation_activity (investigation_id, action_type, previous_state, new_state, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (investigation_id, action_type, prev_str, new_str, timestamp),
    )


def _row_to_record(row: sqlite3.Row, note_count: int = 0) -> InvestigationRecord:
    return InvestigationRecord(
        investigation_id=row["investigation_id"],
        observation_id=row["observation_id"],
        investigation_type=row["investigation_type"],
        review_status=row["review_status"],
        review_disposition=row["review_disposition"],
        title=row["title"],
        analyst_summary=row["analyst_summary"],
        dataset_version=row["dataset_version"],
        is_archived=bool(row["is_archived"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        note_count=note_count,
    )


def _get_investigation_row(conn: sqlite3.Connection, investigation_id: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM investigations WHERE investigation_id = ?",
        (investigation_id.strip(),),
    ).fetchone()
    if row is None:
        raise ObservationNotFoundError(f"Investigation '{investigation_id}' was not found.")
    return row


def create_investigation(settings: Settings, req: InvestigationCreateRequest) -> InvestigationRecord:
    """Validate observation eligibility in DuckDB, then create investigation atomically in SQLite."""
    obs = get_observation_by_id(settings, req.observation_id)
    if req.investigation_type == "financial_anomaly" and obs.population_status != "scored_candidate":
        raise InvalidQueryError(
            f"Cannot create a financial_anomaly investigation for observation '{obs.id}' "
            f"with status '{obs.population_status}'. Only scored candidates are eligible."
        )
    if req.investigation_type == "quality_review" and obs.population_status != "quality_withheld":
        raise InvalidQueryError(
            f"Cannot create a quality_review investigation for observation '{obs.id}' "
            f"with status '{obs.population_status}'. Only quality-withheld observations are eligible."
        )

    now = _utc_now()
    inv_id = _new_id("inv")
    try:
        with open_transaction(settings.resolved_sqlite_path) as conn:
            conn.execute(
                """
                INSERT INTO investigations (
                    investigation_id, observation_id, investigation_type,
                    review_status, review_disposition, title, analyst_summary,
                    dataset_version, is_archived, created_at, updated_at
                ) VALUES (?, ?, ?, 'open', NULL, ?, ?, ?, 0, ?, ?)
                """,
                (
                    inv_id,
                    obs.id,
                    req.investigation_type,
                    req.title,
                    req.analyst_summary,
                    obs.dataset_version,
                    now,
                    now,
                ),
            )
            _log_activity(
                conn,
                inv_id,
                "created",
                None,
                {
                    "observation_id": obs.id,
                    "investigation_type": req.investigation_type,
                    "review_status": "open",
                    "dataset_version": obs.dataset_version,
                },
                now,
            )
            row = _get_investigation_row(conn, inv_id)
    except sqlite3.IntegrityError as exc:
        raise ConflictError(
            f"An active '{req.investigation_type}' investigation already exists for observation '{obs.id}'."
        ) from exc
    return _row_to_record(row, note_count=0)


def list_investigations(
    settings: Settings,
    *,
    review_status: str | None = None,
    review_disposition: str | None = None,
    investigation_type: str | None = None,
    observation_id: str | None = None,
    include_archived: bool = False,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    """List investigations with filtering, pagination, and note counts."""
    if page < 1:
        raise InvalidQueryError("Parameter 'page' must be >= 1.")
    if page_size < 1 or page_size > settings.max_page_size:
        raise InvalidQueryError(f"Parameter 'page_size' must be between 1 and {settings.max_page_size}.")
    offset = (page - 1) * page_size

    clauses = ["1=1"]
    params: list[Any] = []
    if not include_archived:
        clauses.append("i.is_archived = 0")
    if review_status:
        clauses.append("i.review_status = ?")
        params.append(review_status)
    if review_disposition:
        clauses.append("i.review_disposition = ?")
        params.append(review_disposition)
    if investigation_type:
        clauses.append("i.investigation_type = ?")
        params.append(investigation_type)
    if observation_id and observation_id.strip():
        clauses.append("i.observation_id = ?")
        params.append(observation_id.strip())
    where_sql = " AND ".join(clauses)

    with open_readonly(settings.resolved_sqlite_path) as conn:
        total = int(
            conn.execute(f"SELECT COUNT(*) FROM investigations i WHERE {where_sql}", params).fetchone()[0]
        )
        rows = conn.execute(
            f"""
            SELECT i.*, COUNT(n.note_id) AS note_count
            FROM investigations i
            LEFT JOIN investigation_notes n ON n.investigation_id = i.investigation_id
            WHERE {where_sql}
            GROUP BY i.investigation_id
            ORDER BY i.updated_at DESC, i.created_at DESC, i.investigation_id ASC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()
    return {
        "items": [_row_to_record(r, note_count=int(r["note_count"])).model_dump() for r in rows],
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total_items": total,
            "total_pages": compute_total_pages(total, page_size),
        },
        "note": "User-authored review state is stored separately from immutable analytical scores and rankings.",
    }


def _load_analytical_context(settings: Settings, row: sqlite3.Row) -> tuple[bool, bool, str | None, dict[str, Any] | None]:
    obs_id = row["observation_id"]
    inv_type = row["investigation_type"]
    stored_dv = row["dataset_version"]
    try:
        obs = get_observation_by_id(settings, obs_id)
    except ObservationNotFoundError:
        return False, False, f"Observation '{obs_id}' is not present in the current analytical dataset.", None

    dv_match = obs.dataset_version == stored_dv
    stale_reason = (
        None
        if dv_match
        else f"Investigation created against dataset version '{stored_dv}', current version is '{obs.dataset_version}'."
    )
    context: dict[str, Any] = {
        "observation_summary": obs.model_dump(),
        "evidence_preview": get_observation_evidence_links(settings, obs_id, page=1, page_size=10).model_dump(),
    }
    if inv_type == "financial_anomaly" and obs.population_status == "scored_candidate":
        context["anomaly_detail"] = get_anomaly_detail(settings, obs_id)
        context["explanations_preview"] = get_observation_explanations(settings, obs_id, page=1, page_size=10).model_dump()
        context["models"] = get_anomaly_models(settings, obs_id)
        context["suggested_questions"] = get_anomaly_questions(settings, obs_id)
    elif inv_type == "quality_review" and obs.population_status == "quality_withheld":
        context["quality_detail"] = get_quality_observation_detail(settings, obs_id)
    return True, dv_match, stale_reason, context


def get_investigation_detail(settings: Settings, investigation_id: str) -> InvestigationDetailResponse:
    with open_readonly(settings.resolved_sqlite_path) as conn:
        row = _get_investigation_row(conn, investigation_id)
        note_count = int(
            conn.execute(
                "SELECT COUNT(*) FROM investigation_notes WHERE investigation_id = ?",
                (row["investigation_id"],),
            ).fetchone()[0]
        )
    available, dv_match, stale_reason, context = _load_analytical_context(settings, row)
    base = _row_to_record(row, note_count=note_count)
    return InvestigationDetailResponse(
        **base.model_dump(),
        analytical_context_available=available,
        dataset_version_matches_current=dv_match,
        stale_reason=stale_reason,
        analytical_context=context,
    )


def update_investigation(
    settings: Settings,
    investigation_id: str,
    req: InvestigationUpdateRequest,
) -> InvestigationRecord:
    fields_set = req.model_fields_set
    if not fields_set:
        raise InvalidQueryError("At least one updatable field must be provided.")

    now = _utc_now()
    with open_transaction(settings.resolved_sqlite_path) as conn:
        row = _get_investigation_row(conn, investigation_id)
        if bool(row["is_archived"]):
            raise ConflictError("Archived investigations cannot be modified.")

        new_status = req.review_status if "review_status" in fields_set and req.review_status is not None else row["review_status"]
        new_disp = req.review_disposition if "review_disposition" in fields_set else row["review_disposition"]
        new_title = req.title if "title" in fields_set else row["title"]
        new_summary = req.analyst_summary if "analyst_summary" in fields_set else row["analyst_summary"]

        if new_status == "closed" and not new_disp:
            raise InvalidQueryError("Closing an investigation requires a valid review_disposition.")

        changes = False
        if new_status != row["review_status"]:
            _log_activity(conn, row["investigation_id"], "status_changed", row["review_status"], new_status, now)
            changes = True
        if new_disp != row["review_disposition"]:
            _log_activity(conn, row["investigation_id"], "disposition_changed", row["review_disposition"], new_disp, now)
            changes = True
        if new_title != row["title"]:
            _log_activity(conn, row["investigation_id"], "title_updated", row["title"], new_title, now)
            changes = True
        if new_summary != row["analyst_summary"]:
            _log_activity(conn, row["investigation_id"], "summary_updated", row["analyst_summary"], new_summary, now)
            changes = True

        if changes:
            conn.execute(
                """
                UPDATE investigations
                SET review_status = ?, review_disposition = ?, title = ?, analyst_summary = ?, updated_at = ?
                WHERE investigation_id = ?
                """,
                (new_status, new_disp, new_title, new_summary, now, row["investigation_id"]),
            )
        updated = _get_investigation_row(conn, row["investigation_id"])
        note_count = int(
            conn.execute(
                "SELECT COUNT(*) FROM investigation_notes WHERE investigation_id = ?",
                (row["investigation_id"],),
            ).fetchone()[0]
        )
    return _row_to_record(updated, note_count=note_count)


def archive_investigation(settings: Settings, investigation_id: str) -> InvestigationRecord:
    """Deliberately soft-archive an investigation to preserve its activity history."""
    now = _utc_now()
    with open_transaction(settings.resolved_sqlite_path) as conn:
        row = _get_investigation_row(conn, investigation_id)
        if bool(row["is_archived"]):
            raise ConflictError(f"Investigation '{row['investigation_id']}' is already archived.")
        conn.execute(
            "UPDATE investigations SET is_archived = 1, updated_at = ? WHERE investigation_id = ?",
            (now, row["investigation_id"]),
        )
        _log_activity(conn, row["investigation_id"], "archived", {"is_archived": False}, {"is_archived": True}, now)
        updated = _get_investigation_row(conn, row["investigation_id"])
        note_count = int(
            conn.execute(
                "SELECT COUNT(*) FROM investigation_notes WHERE investigation_id = ?",
                (row["investigation_id"],),
            ).fetchone()[0]
        )
    return _row_to_record(updated, note_count=note_count)


# ---------------------------------------------------------------------------
# Notes & Activity History
# ---------------------------------------------------------------------------

def list_notes(settings: Settings, investigation_id: str) -> list[NoteRecord]:
    with open_readonly(settings.resolved_sqlite_path) as conn:
        inv = _get_investigation_row(conn, investigation_id)
        rows = conn.execute(
            "SELECT * FROM investigation_notes WHERE investigation_id = ? ORDER BY created_at ASC, note_id ASC",
            (inv["investigation_id"],),
        ).fetchall()
    return [NoteRecord(**dict(r)) for r in rows]


def create_note(settings: Settings, investigation_id: str, req: NoteCreateRequest) -> NoteRecord:
    now = _utc_now()
    note_id = _new_id("note")
    with open_transaction(settings.resolved_sqlite_path) as conn:
        inv = _get_investigation_row(conn, investigation_id)
        if bool(inv["is_archived"]):
            raise ConflictError("Cannot add notes to an archived investigation.")
        conn.execute(
            "INSERT INTO investigation_notes (note_id, investigation_id, content, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (note_id, inv["investigation_id"], req.content, now, now),
        )
        conn.execute(
            "UPDATE investigations SET updated_at = ? WHERE investigation_id = ?",
            (now, inv["investigation_id"]),
        )
        _log_activity(conn, inv["investigation_id"], "note_created", None, {"note_id": note_id}, now)
        row = conn.execute("SELECT * FROM investigation_notes WHERE note_id = ?", (note_id,)).fetchone()
    return NoteRecord(**dict(row))


def update_note(settings: Settings, investigation_id: str, note_id: str, req: NoteUpdateRequest) -> NoteRecord:
    now = _utc_now()
    with open_transaction(settings.resolved_sqlite_path) as conn:
        inv = _get_investigation_row(conn, investigation_id)
        if bool(inv["is_archived"]):
            raise ConflictError("Cannot edit notes on an archived investigation.")
        existing = conn.execute(
            "SELECT * FROM investigation_notes WHERE note_id = ? AND investigation_id = ?",
            (note_id.strip(), inv["investigation_id"]),
        ).fetchone()
        if existing is None:
            raise ObservationNotFoundError(
                f"Note '{note_id}' not found under investigation '{inv['investigation_id']}'."
            )
        conn.execute(
            "UPDATE investigation_notes SET content = ?, updated_at = ? WHERE note_id = ? AND investigation_id = ?",
            (req.content, now, existing["note_id"], inv["investigation_id"]),
        )
        conn.execute(
            "UPDATE investigations SET updated_at = ? WHERE investigation_id = ?",
            (now, inv["investigation_id"]),
        )
        _log_activity(
            conn,
            inv["investigation_id"],
            "note_updated",
            {"note_id": existing["note_id"]},
            {"note_id": existing["note_id"]},
            now,
        )
        row = conn.execute("SELECT * FROM investigation_notes WHERE note_id = ?", (existing["note_id"],)).fetchone()
    return NoteRecord(**dict(row))


def delete_note(settings: Settings, investigation_id: str, note_id: str) -> dict[str, Any]:
    now = _utc_now()
    with open_transaction(settings.resolved_sqlite_path) as conn:
        inv = _get_investigation_row(conn, investigation_id)
        if bool(inv["is_archived"]):
            raise ConflictError("Cannot delete notes on an archived investigation.")
        existing = conn.execute(
            "SELECT * FROM investigation_notes WHERE note_id = ? AND investigation_id = ?",
            (note_id.strip(), inv["investigation_id"]),
        ).fetchone()
        if existing is None:
            raise ObservationNotFoundError(
                f"Note '{note_id}' not found under investigation '{inv['investigation_id']}'."
            )
        conn.execute(
            "DELETE FROM investigation_notes WHERE note_id = ? AND investigation_id = ?",
            (existing["note_id"], inv["investigation_id"]),
        )
        conn.execute(
            "UPDATE investigations SET updated_at = ? WHERE investigation_id = ?",
            (now, inv["investigation_id"]),
        )
        _log_activity(conn, inv["investigation_id"], "note_deleted", {"note_id": existing["note_id"]}, None, now)
    return {"deleted": True, "note_id": existing["note_id"], "investigation_id": inv["investigation_id"]}


def list_activity(settings: Settings, investigation_id: str) -> list[ActivityRecord]:
    with open_readonly(settings.resolved_sqlite_path) as conn:
        inv = _get_investigation_row(conn, investigation_id)
        rows = conn.execute(
            "SELECT * FROM investigation_activity WHERE investigation_id = ? ORDER BY activity_id ASC",
            (inv["investigation_id"],),
        ).fetchall()
    return [ActivityRecord(**dict(r)) for r in rows]
