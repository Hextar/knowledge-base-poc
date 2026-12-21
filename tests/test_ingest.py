from __future__ import annotations

from pathlib import Path

from kb.pipeline.publish import process_event
from kb.store import get_document, pending_events
from kb.worker import ingest_once, poll_sources, process_pending


def test_reprocessing_same_event_is_idempotent(kb_env: Path) -> None:
    poll_sources()
    process_pending()
    doc = get_document("policies:ferie-italia")
    assert doc is not None
    version = doc["current_version"]
    event = {
        "doc_id": "policies:ferie-italia",
        "source": "policies",
        "event_type": "update",
        "payload": {
            "path": str(kb_env / "sources" / "policies" / "ferie-italia.md"),
            "raw": (kb_env / "sources" / "policies" / "ferie-italia.md").read_text(encoding="utf-8"),
        },
    }
    process_event(event)
    process_event(event)
    again = get_document("policies:ferie-italia")
    assert again is not None
    assert again["current_version"] == version


def test_metadata_only_update_keeps_version(kb_env: Path) -> None:
    path = kb_env / "sources" / "policies" / "rimborsi-spese.md"
    text = path.read_text(encoding="utf-8").replace("language: it", "language: it\n")
    # Change only a metadata field, not the body.
    path.write_text(text.replace("authority: 10", "authority: 11"), encoding="utf-8")
    before = get_document("policies:rimborsi-spese")
    assert before is not None
    ingest_once()
    after = get_document("policies:rimborsi-spese")
    assert after is not None
    assert after["current_version"] == before["current_version"]
    assert after["authority"] == 11


def test_rebuild_from_scratch_same_documents(kb_env: Path) -> None:
    first = {doc["doc_id"] for doc in __import__("kb.store", fromlist=["list_documents"]).list_documents()}
    for leftover in pending_events():
        process_pending()
        break
    db = kb_env / "kb.db"
    lance = kb_env / "lancedb"
    if db.exists():
        db.unlink()
    if lance.exists():
        import shutil

        shutil.rmtree(lance)
    ingest_once()
    second = {doc["doc_id"] for doc in __import__("kb.store", fromlist=["list_documents"]).list_documents()}
    assert first == second
