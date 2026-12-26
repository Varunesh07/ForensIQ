"""Lightweight SQLite schema initialization, versioning, and connection management."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA_VERSION = "1"

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS schema_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS investigations (
    investigation_id TEXT PRIMARY KEY,
    observation_id TEXT NOT NULL,
    investigation_type TEXT NOT NULL
        CHECK (investigation_type IN ('financial_anomaly', 'quality_review')),
    review_status TEXT NOT NULL DEFAULT 'open'
        CHECK (review_status IN ('open', 'in_review', 'closed')),
    review_disposition TEXT
        CHECK (
            review_disposition IS NULL OR review_disposition IN (
                'unusual_financial_behaviour',
                'explained_exceptional_event',
                'data_quality_or_scope_issue',
                'further_investigation_required',
                'inconclusive'
            )
        ),
    title TEXT CHECK (title IS NULL OR length(title) <= 200),
    analyst_summary TEXT CHECK (analyst_summary IS NULL OR length(analyst_summary) <= 4000),
    dataset_version TEXT NOT NULL,
    is_archived INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_active_investigation_obs_type
    ON investigations(observation_id, investigation_type)
    WHERE is_archived = 0;

CREATE INDEX IF NOT EXISTS idx_investigations_observation_id
    ON investigations(observation_id);

CREATE INDEX IF NOT EXISTS idx_investigations_status
    ON investigations(review_status);

CREATE INDEX IF NOT EXISTS idx_investigations_disposition
    ON investigations(review_disposition);

CREATE INDEX IF NOT EXISTS idx_investigations_archived
    ON investigations(is_archived);

CREATE TABLE IF NOT EXISTS investigation_notes (
    note_id TEXT PRIMARY KEY,
    investigation_id TEXT NOT NULL
        REFERENCES investigations(investigation_id) ON DELETE CASCADE,
    content TEXT NOT NULL CHECK (length(trim(content)) > 0 AND length(content) <= 5000),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_notes_investigation_id
    ON investigation_notes(investigation_id);

CREATE TABLE IF NOT EXISTS investigation_activity (
    activity_id INTEGER PRIMARY KEY AUTOINCREMENT,
    investigation_id TEXT NOT NULL
        REFERENCES investigations(investigation_id) ON DELETE CASCADE,
    action_type TEXT NOT NULL,
    previous_state TEXT,
    new_state TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_activity_investigation_id
    ON investigation_activity(investigation_id);
"""


def _connect(db_path: Path) -> sqlite3.Connection:
    resolved = db_path.resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(resolved), timeout=5.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


def init_database(db_path: Path) -> str:
    """Idempotently initialize SQLite schema and verify compatible schema version."""
    conn = _connect(db_path)
    try:
        conn.execute("PRAGMA journal_mode = WAL;")
        # executescript() manages its own implicit commit; run it before explicit BEGIN.
        conn.executescript(_SCHEMA_SQL)
        conn.execute("BEGIN IMMEDIATE;")
        row = conn.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        ).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO schema_meta (key, value) VALUES ('schema_version', ?)",
                (SCHEMA_VERSION,),
            )
            current = SCHEMA_VERSION
        else:
            current = str(row["value"])
            if current != SCHEMA_VERSION:
                raise ValueError(
                    f"Unsupported investigation schema version '{current}', expected '{SCHEMA_VERSION}'."
                )
        conn.execute("COMMIT;")
        return current
    except Exception:
        if conn.in_transaction:
            conn.execute("ROLLBACK;")
        raise
    finally:
        conn.close()


@contextmanager
def open_transaction(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Open a short-lived SQLite connection with an explicit atomic transaction."""
    conn = _connect(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE;")
        yield conn
        conn.execute("COMMIT;")
    except Exception:
        if conn.in_transaction:
            conn.execute("ROLLBACK;")
        raise
    finally:
        conn.close()


@contextmanager
def open_readonly(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Open a short-lived connection for read-only queries."""
    conn = _connect(db_path)
    try:
        yield conn
    finally:
        conn.close()
