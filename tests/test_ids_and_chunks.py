"""Requirement 5.1 / 5.2: canonical IDs, chunk headers, inherited metadata."""

from __future__ import annotations

from pathlib import Path

from kb.models import make_chunk_id, make_doc_id
from kb.pipeline.chunk import chunk_document
from kb.pipeline.normalize import from_policy
from kb.search import current_chunks_for
from kb.store import get_document


def test_document_and_chunk_ids_follow_the_spec() -> None:
    doc_id = make_doc_id("policies", "ferie-italia")
    assert doc_id == "policies:ferie-italia"
    chunk_id = make_chunk_id(doc_id, 2, 0)
    assert chunk_id == "policies:ferie-italia#2#0"
    assert "sha" not in chunk_id


def test_policy_chunks_inherit_scope_region_validity_and_groups(kb_env: Path) -> None:
    path = kb_env / "sources" / "policies" / "smart-working-italia.md"
    doc = from_policy(str(path), path.read_text(encoding="utf-8"))
    chunks = chunk_document(doc, version=1, updated_at="2026-12-21T00:00:00+00:00")
    assert chunks
    for chunk in chunks:
        assert chunk.chunk_id == make_chunk_id(doc.doc_id, 1, chunk.position)
        assert chunk.scope == "smart_working"
        assert chunk.region == "EU"
        assert chunk.groups == ["employees"]
        assert chunk.valid_from == "2025-01-01"
        assert "Title: Policy smart working Italia" in chunk.text
        assert "Version: 1" in chunk.text


def test_indexed_chunks_keep_inherited_metadata(kb_env: Path) -> None:
    stored = get_document("policies:ferie-canada")
    assert stored is not None
    chunks = current_chunks_for("policies:ferie-canada")
    assert chunks
    for chunk in chunks:
        assert chunk["scope"] == stored["scope"]
        assert chunk["region"] == stored["region"]
        assert chunk["groups"] == stored["groups"]
        assert chunk["valid_from"] == stored["valid_from"]
        assert int(chunk["version"]) == int(stored["current_version"])
