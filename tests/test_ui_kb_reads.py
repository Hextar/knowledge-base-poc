"""Console and chat reads must not create kb.db."""

from __future__ import annotations

from pathlib import Path

from kb.store import get_document, list_events, source_state


def test_console_reads_do_not_create_the_database(tmp_path: Path, monkeypatch) -> None:
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setenv("DATA_DIR", str(data))
    db = data / "kb.db"

    assert list_events() == []
    state = source_state("policies")
    assert state["paused"] is False
    assert get_document("policies:ferie-italia") is None
    assert not db.exists()
