"""Requirement 5.1: republishing repairs a SQLite/LanceDB current-version mismatch."""

from __future__ import annotations

from pathlib import Path

from kb.pipeline.publish import process_event
from kb.search import current_chunks_for, mark_current
from kb.store import get_document


def test_reprocess_restores_current_chunks_after_index_drift(kb_env: Path) -> None:
    doc = get_document("policies:ferie-italia")
    assert doc is not None
    version = int(doc["current_version"])
    mark_current("policies:ferie-italia", version + 99)
    assert current_chunks_for("policies:ferie-italia") == []

    path = kb_env / "sources" / "policies" / "ferie-italia.md"
    process_event(
        {
            "doc_id": "policies:ferie-italia",
            "source": "policies",
            "event_type": "update",
            "payload": {
                "path": str(path),
                "raw": path.read_text(encoding="utf-8"),
            },
        }
    )

    repaired = get_document("policies:ferie-italia")
    chunks = current_chunks_for("policies:ferie-italia")
    assert repaired is not None
    assert repaired["current_version"] == version
    assert chunks
    assert all(int(chunk["version"]) == version for chunk in chunks)
