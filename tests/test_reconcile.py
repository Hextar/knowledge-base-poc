"""Requirement 5.1.5–5.1.6: tombstones, mass-delete pause, confirmation."""

from __future__ import annotations

import json
from pathlib import Path

from kb.authz import set_session_user
from kb.connectors.reconciler import reconcile_all
from kb.search import current_chunks_for
from kb.store import get_document, source_state
from kb.tools import search_knowledge
from kb.worker import process_pending


def test_deleted_document_loses_chunks_and_search_hits(kb_env: Path) -> None:
    faq_file = kb_env / "sources" / "faq.json"
    payload = json.loads(faq_file.read_text(encoding="utf-8"))
    payload["faqs"] = [item for item in payload["faqs"] if item["id"] != "faq-badge"]
    faq_file.write_text(json.dumps(payload), encoding="utf-8")
    reconcile_all()
    process_pending()
    doc = get_document("faq:faq-badge")
    assert doc is not None and doc["deleted"] is True
    assert current_chunks_for("faq:faq-badge") == []
    set_session_user("giulia")
    ids = [item["citation"]["doc_id"] for item in search_knowledge("badge")["results"]]
    assert "faq:faq-badge" not in ids


def test_mass_delete_stays_paused_until_confirmed(kb_env: Path) -> None:
    folder = kb_env / "sources" / "policies"
    for path in folder.glob("*.md"):
        if path.name != "codice-di-condotta.md":
            path.unlink()
    first = next(item for item in reconcile_all() if item["source"] == "policies")
    process_pending()
    assert first["paused"] is True
    assert get_document("policies:ferie-italia")["deleted"] is False

    confirmed = next(
        item for item in reconcile_all(confirm_mass_delete=True) if item["source"] == "policies"
    )
    process_pending()
    assert confirmed["paused"] is False
    assert source_state("policies")["paused"] is False
    assert get_document("policies:ferie-italia")["deleted"] is True
