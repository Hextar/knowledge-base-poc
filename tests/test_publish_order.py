"""Requirement 5.1.2: chunks land in LanceDB before SQLite marks the version current."""

from __future__ import annotations

from pathlib import Path

from kb.pipeline import publish
from kb.search import chunks_for_version
from kb.store import get_document
from kb.worker import ingest_once


def test_new_version_chunks_exist_before_sqlite_marks_current(
    kb_env: Path, monkeypatch
) -> None:
    seen: dict[str, object] = {}
    real_upsert = publish.upsert_chunks
    real_write = publish._write_document_row

    def upsert(chunks):
        doc_id = chunks[0].doc_id
        current = get_document(doc_id)
        seen["sqlite_during_upsert"] = None if current is None else current["current_version"]
        seen["chunk_version"] = chunks[0].version
        seen["staged_current"] = chunks[0].is_current
        return real_upsert(chunks)

    def write_row(conn, doc, version, meta_hash, now):
        seen["chunks_before_sqlite"] = bool(chunks_for_version(doc.doc_id, version))
        seen["sqlite_write_version"] = version
        return real_write(conn, doc, version, meta_hash, now)

    monkeypatch.setattr(publish, "upsert_chunks", upsert)
    monkeypatch.setattr(publish, "_write_document_row", write_row)

    path = kb_env / "sources" / "policies" / "ferie-italia.md"
    before = get_document("policies:ferie-italia")
    assert before is not None
    path.write_text(
        path.read_text(encoding="utf-8").replace("26 giorni di ferie", "28 giorni di ferie"),
        encoding="utf-8",
    )
    ingest_once()

    after = get_document("policies:ferie-italia")
    assert after is not None
    assert after["current_version"] == before["current_version"] + 1
    assert seen["staged_current"] is False
    assert seen["sqlite_during_upsert"] == before["current_version"]
    assert seen["chunk_version"] == after["current_version"]
    assert seen["chunks_before_sqlite"] is True
    assert seen["sqlite_write_version"] == after["current_version"]
