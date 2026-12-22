"""Requirement 5.5: the console writes sources and users.yaml, never the KB."""

from __future__ import annotations

from pathlib import Path

CONSOLE = Path(__file__).resolve().parent.parent / "app" / "console" / "app.py"


def test_console_does_not_write_the_knowledge_base() -> None:
    source = CONSOLE.read_text(encoding="utf-8")
    forbidden = [
        "publish_event",
        "publish_document",
        "upsert_chunks",
        "lancedb",
        "ingest_once",
        "process_pending",
        "init_db",
        "set_source_paused",
    ]
    for name in forbidden:
        assert name not in source, f"console writes the KB through {name}"
    assert "users.yaml" in source or "users_path" in source
    assert "reconcile.request" in source or "reconcile_request_path" in source
    assert "employees.json" in source or "employees_path" in source
