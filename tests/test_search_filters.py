"""Requirement 5.2: LanceDB predicates quote document and chunk IDs."""

from __future__ import annotations

from kb.search import chunk_ids_filter, doc_filter, doc_version_filter


def test_lance_filters_quote_embedded_apostrophes() -> None:
    assert doc_filter("policies:o'reilly") == "doc_id = 'policies:o''reilly'"
    assert (
        doc_version_filter("policies:o'reilly", 2)
        == "doc_id = 'policies:o''reilly' AND version = 2"
    )
    assert chunk_ids_filter(["faq:o'reilly#1#0"]) == "chunk_id IN ('faq:o''reilly#1#0')"
