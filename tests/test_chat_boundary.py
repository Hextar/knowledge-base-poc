"""Requirement 5.5: the chat asks the assistant; the worker owns the knowledge base."""

from __future__ import annotations

from pathlib import Path

CHAT = Path(__file__).resolve().parent.parent / "app" / "chat" / "app.py"


def test_chat_does_not_write_or_ingest_the_knowledge_base() -> None:
    source = CHAT.read_text(encoding="utf-8")
    forbidden = [
        "init_db",
        "ingest_once",
        "publish_event",
        "publish_document",
        "upsert_chunks",
        "lancedb",
        "process_pending",
    ]
    for name in forbidden:
        assert name not in source, f"chat writes the KB through {name}"
