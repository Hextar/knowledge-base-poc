"""Idempotent publication of canonical documents into SQLite and LanceDB."""

from __future__ import annotations

import json
from pathlib import Path

from kb.config import originals_dir
from kb.models import CanonicalDocument, metadata_hash
from kb.pipeline.chunk import chunk_document
from kb.pipeline.embed import embed_texts
from kb.search import (
    chunks_for_version,
    delete_doc_chunks,
    index_matches_current,
    mark_current,
    update_metadata,
    upsert_chunks,
)
from kb.store import (
    connect,
    delete_connector_index,
    get_document,
    transaction,
    upsert_connector_index,
    utcnow,
)


def _save_original(doc: CanonicalDocument, version: int, raw: str) -> None:
    folder = originals_dir() / doc.doc_id.replace(":", "_")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"v{version}.txt").write_text(raw, encoding="utf-8")


def _write_document_row(conn, doc: CanonicalDocument, version: int, meta_hash: str, now: str) -> None:
    conn.execute(
        """
        INSERT INTO documents (
            doc_id, source, source_id, current_version, deleted, content_hash,
            metadata_hash, title, scope, region, country, groups_json, valid_from,
            valid_to, effective_date, supersedes, authority, language, updated_at
        ) VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(doc_id) DO UPDATE SET
            current_version = excluded.current_version,
            deleted = 0,
            content_hash = excluded.content_hash,
            metadata_hash = excluded.metadata_hash,
            title = excluded.title,
            scope = excluded.scope,
            region = excluded.region,
            country = excluded.country,
            groups_json = excluded.groups_json,
            valid_from = excluded.valid_from,
            valid_to = excluded.valid_to,
            effective_date = excluded.effective_date,
            supersedes = excluded.supersedes,
            authority = excluded.authority,
            language = excluded.language,
            updated_at = excluded.updated_at
        """,
        (
            doc.doc_id,
            doc.source,
            doc.source_id,
            version,
            doc.content_hash,
            meta_hash,
            doc.title,
            doc.scope,
            doc.region,
            doc.country,
            json.dumps(doc.groups),
            doc.valid_from,
            doc.valid_to,
            doc.effective_date,
            doc.supersedes,
            doc.authority,
            doc.language,
            now,
        ),
    )


def _write_chunks(doc: CanonicalDocument, version: int, now: str) -> None:
    chunks = chunk_document(doc, version, now)
    vectors = embed_texts([chunk.text for chunk in chunks])
    for chunk, vector in zip(chunks, vectors, strict=True):
        chunk.vector = vector
        chunk.is_current = False
    upsert_chunks(chunks)
    mark_current(doc.doc_id, version)
    delete_doc_chunks(doc.doc_id, keep_version=version)


def _ensure_current_index(doc: CanonicalDocument, version: int, now: str) -> None:
    if index_matches_current(doc.doc_id, version):
        return
    if chunks_for_version(doc.doc_id, version):
        mark_current(doc.doc_id, version)
        delete_doc_chunks(doc.doc_id, keep_version=version)
        return
    _write_chunks(doc, version, now)


def publish_document(doc: CanonicalDocument, raw: str, reason: str) -> dict[str, str | int]:
    existing = get_document(doc.doc_id)
    meta_hash = metadata_hash(doc.metadata_payload())
    now = utcnow()

    if (
        existing
        and not existing["deleted"]
        and existing["content_hash"] == doc.content_hash
        and existing["metadata_hash"] == meta_hash
    ):
        _ensure_current_index(doc, int(existing["current_version"]), now)
        _record_published(doc)
        return {"status": "unchanged", "version": existing["current_version"]}

    if (
        existing
        and not existing["deleted"]
        and existing["content_hash"] == doc.content_hash
        and existing["metadata_hash"] != meta_hash
    ):
        with transaction() as conn:
            _write_document_row(conn, doc, existing["current_version"], meta_hash, now)
            conn.execute(
                """
                UPDATE document_versions
                SET metadata_json = ?, title = ?
                WHERE doc_id = ? AND version = ?
                """,
                (
                    json.dumps(doc.metadata_payload()),
                    doc.title,
                    doc.doc_id,
                    existing["current_version"],
                ),
            )
        update_metadata(
            doc.doc_id,
            {
                "title": doc.title,
                "scope": doc.scope,
                "region": doc.region,
                "country": doc.country,
                "groups": list(doc.groups),
                "valid_from": doc.valid_from,
                "valid_to": doc.valid_to,
                "effective_date": doc.effective_date,
                "supersedes": doc.supersedes,
                "authority": doc.authority,
                "language": doc.language,
                "updated_at": now,
            },
        )
        _ensure_current_index(doc, int(existing["current_version"]), now)
        _record_published(doc)
        return {"status": "metadata", "version": existing["current_version"]}

    version = 1 if existing is None else int(existing["current_version"] or 0) + 1

    _save_original(doc, version, raw)

    with transaction() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO document_versions
                (doc_id, version, title, content, content_hash, metadata_json, reason, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                doc.doc_id,
                version,
                doc.title,
                doc.content,
                doc.content_hash,
                json.dumps(doc.metadata_payload()),
                reason,
                now,
            ),
        )
        _write_document_row(conn, doc, version, meta_hash, now)

    _write_chunks(doc, version, now)
    _record_published(doc)
    return {"status": "published", "version": version}


def _record_published(doc: CanonicalDocument) -> None:
    upsert_connector_index(
        doc.source,
        doc.source_id,
        doc.doc_id,
        doc.content_hash,
        metadata_hash(doc.metadata_payload()),
    )


def delete_document(doc_id: str) -> dict[str, str]:
    existing = get_document(doc_id)
    if existing is None:
        return {"status": "missing"}
    if existing["deleted"]:
        delete_doc_chunks(doc_id)
        delete_connector_index(existing["source"], existing["source_id"])
        return {"status": "already_deleted"}
    now = utcnow()
    with transaction() as conn:
        conn.execute(
            """
            UPDATE documents
            SET deleted = 1, updated_at = ?
            WHERE doc_id = ?
            """,
            (now, doc_id),
        )
    delete_doc_chunks(doc_id)
    delete_connector_index(existing["source"], existing["source_id"])
    return {"status": "deleted"}


def process_event(event: dict) -> None:
    event_type = event["event_type"]
    payload = event["payload"]
    if event_type == "delete":
        delete_document(event["doc_id"])
        return
    raw = payload.get("raw") or ""
    source = event["source"]
    if source == "policies":
        from kb.pipeline.normalize import from_policy

        doc = from_policy(payload["path"], raw)
    elif source == "faq":
        from kb.pipeline.normalize import from_faq

        doc = from_faq(payload["item"])
    else:
        raise ValueError(f"unknown source {source}")
    reason = "created" if event_type == "create" else "updated"
    publish_document(doc, raw, reason)


def reprocess_from_originals() -> None:
    """Rebuild is done by replaying source files through the connectors."""
    from kb.worker import ingest_once

    ingest_once()
