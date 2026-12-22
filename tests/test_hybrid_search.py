"""Requirement 5.2: hybrid search fails closed when the index query fails."""

from __future__ import annotations

from pathlib import Path

import pytest

from kb.search import hybrid_search


class _VectorOnlyQuery:
    def where(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def to_list(self) -> list[dict]:
        return [{"chunk_id": "fallback", "groups": ["employees"]}]


class _BrokenHybridTable:
    def count_rows(self) -> int:
        return 1

    def search(self, *args, **kwargs):
        if kwargs.get("query_type") == "hybrid":
            raise RuntimeError("fts missing")
        return _VectorOnlyQuery()


def test_hybrid_search_raises_when_the_index_fails(
    kb_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("kb.search.open_table", lambda: _BrokenHybridTable())
    monkeypatch.setattr("kb.search.embed_query", lambda query: [0.0] * 384)
    with pytest.raises(RuntimeError, match="fts missing"):
        hybrid_search("ferie", "EU", ["employees"], "2026-12-22")
