"""SQLite schema for documents, versions, events, sources, and audit."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from kb.config import db_path, originals_dir

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    doc_id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    source_id TEXT NOT NULL,
    current_version INTEGER NOT NULL DEFAULT 0,
    deleted INTEGER NOT NULL DEFAULT 0,
    content_hash TEXT NOT NULL DEFAULT '',
    metadata_hash TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL DEFAULT '',
    scope TEXT NOT NULL DEFAULT '',
    region TEXT NOT NULL DEFAULT '',
    country TEXT NOT NULL DEFAULT '',
    groups_json TEXT NOT NULL DEFAULT '[]',
    valid_from TEXT NOT NULL DEFAULT '',
    valid_to TEXT NOT NULL DEFAULT '',
    effective_date TEXT NOT NULL DEFAULT '',
    supersedes TEXT NOT NULL DEFAULT '',
    authority INTEGER NOT NULL DEFAULT 0,
    language TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS document_versions (
    doc_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (doc_id, version)
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id TEXT NOT NULL,
    source TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    processed_at TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT
);

CREATE TABLE IF NOT EXISTS source_state (
    source TEXT PRIMARY KEY,
    paused INTEGER NOT NULL DEFAULT 0,
    pause_reason TEXT NOT NULL DEFAULT '',
    last_poll_at TEXT NOT NULL DEFAULT '',
    last_reconcile_at TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS connector_index (
    source TEXT NOT NULL,
    source_id TEXT NOT NULL,
    doc_id TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    metadata_hash TEXT NOT NULL,
    PRIMARY KEY (source, source_id)
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    user_id TEXT NOT NULL,
    tool TEXT NOT NULL,
    query TEXT NOT NULL DEFAULT '',
    returned_json TEXT NOT NULL,
    discarded_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_pending ON events (processed_at, id);
CREATE INDEX IF NOT EXISTS idx_events_doc ON events (doc_id, id);
"""


def utcnow() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def database_exists(path: Path | None = None) -> bool:
    return (path or db_path()).is_file()


def connect(path: Path | None = None, *, write: bool = False) -> sqlite3.Connection:
    # Readers fail if the file is missing. Writers create the parent directory.
    db = path or db_path()
    if write:
        db.parent.mkdir(parents=True, exist_ok=True)
    elif not db.is_file():
        raise FileNotFoundError(str(db))
    conn = sqlite3.connect(db, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    if write:
        # DELETE is required: WAL is unsafe on the Docker Desktop bind mount used by compose.
        conn.execute("PRAGMA journal_mode = DELETE")
    return conn


def init_db(path: Path | None = None) -> None:
    originals_dir().mkdir(parents=True, exist_ok=True)
    with connect(path, write=True) as conn:
        conn.executescript(SCHEMA)
        for source in ("policies", "faq"):
            conn.execute(
                "INSERT OR IGNORE INTO source_state (source) VALUES (?)",
                (source,),
            )
        conn.commit()


@contextmanager
def transaction(path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = connect(path, write=True)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {key: row[key] for key in row.keys()}


def get_document(doc_id: str) -> dict[str, Any] | None:
    if not database_exists():
        return None
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM documents WHERE doc_id = ?", (doc_id,)
        ).fetchone()
    data = row_to_dict(row)
    if data is None:
        return None
    data["groups"] = json.loads(data.pop("groups_json"))
    data["deleted"] = bool(data["deleted"])
    return data


def list_documents(include_deleted: bool = False) -> list[dict[str, Any]]:
    if not database_exists():
        return []
    sql = "SELECT * FROM documents"
    if not include_deleted:
        sql += " WHERE deleted = 0"
    sql += " ORDER BY doc_id"
    with connect() as conn:
        rows = conn.execute(sql).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        data = row_to_dict(row)
        assert data is not None
        data["groups"] = json.loads(data.pop("groups_json"))
        data["deleted"] = bool(data["deleted"])
        out.append(data)
    return out


def get_version(doc_id: str, version: int) -> dict[str, Any] | None:
    if not database_exists():
        return None
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM document_versions WHERE doc_id = ? AND version = ?",
            (doc_id, version),
        ).fetchone()
    data = row_to_dict(row)
    if data is None:
        return None
    data["metadata"] = json.loads(data.pop("metadata_json"))
    return data


def list_versions(doc_id: str) -> list[dict[str, Any]]:
    if not database_exists():
        return []
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM document_versions
            WHERE doc_id = ?
            ORDER BY version
            """,
            (doc_id,),
        ).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        data = row_to_dict(row)
        assert data is not None
        data["metadata"] = json.loads(data.pop("metadata_json"))
        out.append(data)
    return out


def publish_event(
    doc_id: str,
    source: str,
    event_type: str,
    payload: dict[str, Any],
) -> int:
    with transaction() as conn:
        cur = conn.execute(
            """
            INSERT INTO events (doc_id, source, event_type, payload_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (doc_id, source, event_type, json.dumps(payload), utcnow()),
        )
        return int(cur.lastrowid)


def has_pending_event(doc_id: str) -> bool:
    if not database_exists():
        return False
    with connect() as conn:
        row = conn.execute(
            """
            SELECT 1 FROM events
            WHERE doc_id = ? AND processed_at IS NULL
            LIMIT 1
            """,
            (doc_id,),
        ).fetchone()
    return row is not None


def pending_events() -> list[dict[str, Any]]:
    if not database_exists():
        return []
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM events
            WHERE processed_at IS NULL
            ORDER BY id
            """
        ).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        data = row_to_dict(row)
        assert data is not None
        data["payload"] = json.loads(data.pop("payload_json"))
        out.append(data)
    return out


def list_events(limit: int = 200) -> list[dict[str, Any]]:
    if not database_exists():
        return []
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM events ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        data = row_to_dict(row)
        assert data is not None
        data["payload"] = json.loads(data.pop("payload_json"))
        out.append(data)
    return out


def mark_event_processed(event_id: int, error: str | None = None) -> None:
    with transaction() as conn:
        if error:
            # Keep processed_at empty so the worker retries this event later.
            conn.execute(
                """
                UPDATE events
                SET attempts = attempts + 1, last_error = ?
                WHERE id = ?
                """,
                (error, event_id),
            )
        else:
            conn.execute(
                """
                UPDATE events
                SET processed_at = ?, attempts = attempts + 1, last_error = NULL
                WHERE id = ?
                """,
                (utcnow(), event_id),
            )


def source_state(source: str) -> dict[str, Any]:
    if not database_exists():
        return {
            "source": source,
            "paused": False,
            "pause_reason": "",
            "last_poll_at": "",
            "last_reconcile_at": "",
        }
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM source_state WHERE source = ?", (source,)
        ).fetchone()
    data = row_to_dict(row)
    if data is None:
        return {
            "source": source,
            "paused": False,
            "pause_reason": "",
            "last_poll_at": "",
            "last_reconcile_at": "",
        }
    data["paused"] = bool(data["paused"])
    return data


def set_source_paused(source: str, paused: bool, reason: str = "") -> None:
    with transaction() as conn:
        conn.execute(
            """
            UPDATE source_state
            SET paused = ?, pause_reason = ?
            WHERE source = ?
            """,
            (1 if paused else 0, reason, source),
        )


def touch_poll(source: str) -> None:
    with transaction() as conn:
        conn.execute(
            "UPDATE source_state SET last_poll_at = ? WHERE source = ?",
            (utcnow(), source),
        )


def touch_reconcile(source: str) -> None:
    with transaction() as conn:
        conn.execute(
            "UPDATE source_state SET last_reconcile_at = ? WHERE source = ?",
            (utcnow(), source),
        )


def upsert_connector_index(
    source: str,
    source_id: str,
    doc_id: str,
    content_hash: str,
    metadata_hash: str,
) -> None:
    with transaction() as conn:
        conn.execute(
            """
            INSERT INTO connector_index
                (source, source_id, doc_id, content_hash, metadata_hash)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(source, source_id) DO UPDATE SET
                doc_id = excluded.doc_id,
                content_hash = excluded.content_hash,
                metadata_hash = excluded.metadata_hash
            """,
            (source, source_id, doc_id, content_hash, metadata_hash),
        )


def get_connector_index(source: str, source_id: str) -> dict[str, Any] | None:
    if not database_exists():
        return None
    with connect() as conn:
        row = conn.execute(
            """
            SELECT * FROM connector_index
            WHERE source = ? AND source_id = ?
            """,
            (source, source_id),
        ).fetchone()
    return row_to_dict(row)


def list_connector_ids(source: str) -> set[str]:
    if not database_exists():
        return set()
    with connect() as conn:
        rows = conn.execute(
            "SELECT source_id FROM connector_index WHERE source = ?",
            (source,),
        ).fetchall()
    return {row["source_id"] for row in rows}


def delete_connector_index(source: str, source_id: str) -> None:
    with transaction() as conn:
        conn.execute(
            "DELETE FROM connector_index WHERE source = ? AND source_id = ?",
            (source, source_id),
        )


def write_audit(
    user_id: str,
    tool: str,
    query: str,
    returned: list[str],
    discarded: list[dict[str, Any]],
) -> None:
    if not database_exists():
        return
    with transaction() as conn:
        conn.execute(
            """
            INSERT INTO audit_log
                (ts, user_id, tool, query, returned_json, discarded_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                utcnow(),
                user_id,
                tool,
                query,
                json.dumps(returned),
                json.dumps(discarded),
            ),
        )


def list_audit(user_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
    if not database_exists():
        return []
    sql = "SELECT * FROM audit_log"
    params: list[Any] = []
    if user_id:
        sql += " WHERE user_id = ?"
        params.append(user_id)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    with connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        data = row_to_dict(row)
        assert data is not None
        data["returned"] = json.loads(data.pop("returned_json"))
        data["discarded"] = json.loads(data.pop("discarded_json"))
        out.append(data)
    return out
