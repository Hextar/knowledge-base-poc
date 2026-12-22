"""Requirement 5.1: the connector index advances only after a successful publish."""

from __future__ import annotations

from pathlib import Path

from kb.store import get_connector_index, get_document, pending_events
from kb.worker import poll_sources, process_pending


def test_poll_does_not_advance_the_connector_index_before_publish(kb_env: Path) -> None:
    path = kb_env / "sources" / "policies" / "ferie-italia.md"
    original = path.read_text(encoding="utf-8")
    before = get_connector_index("policies", "ferie-italia")
    assert before is not None
    path.write_text(original.replace("26 giorni di ferie", "28 giorni di ferie"), encoding="utf-8")

    poll_sources()
    pending = [event for event in pending_events() if event["doc_id"] == "policies:ferie-italia"]
    assert pending
    after_poll = get_connector_index("policies", "ferie-italia")
    assert after_poll is not None
    assert after_poll["content_hash"] == before["content_hash"]

    poll_sources()
    pending_again = [event for event in pending_events() if event["doc_id"] == "policies:ferie-italia"]
    assert len(pending_again) == 1

    process_pending()
    published = get_document("policies:ferie-italia")
    indexed = get_connector_index("policies", "ferie-italia")
    assert published is not None and indexed is not None
    assert indexed["content_hash"] == published["content_hash"]
    assert indexed["content_hash"] != before["content_hash"]
