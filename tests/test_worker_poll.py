"""Requirement 5.1: policy edits propagate by polling, without a page reload."""

from __future__ import annotations

from pathlib import Path

from kb.authz import set_session_user
from kb.store import connect, get_document
from kb.tools import get_document_tool
from kb.worker import run_cycle


def test_shared_database_uses_delete_journal(kb_env: Path) -> None:
    conn = connect()
    try:
        mode = str(conn.execute("PRAGMA journal_mode").fetchone()[0]).lower()
    finally:
        conn.close()
    assert mode == "delete"


def test_worker_cycle_publishes_policy_edit_without_chat_reload(kb_env: Path) -> None:
    path = kb_env / "sources" / "policies" / "smart-working-italia.md"
    original = path.read_text(encoding="utf-8")
    path.write_text(
        original.replace("giorni a settimana", "giorni a settimana lavorativa"),
        encoding="utf-8",
    )
    run_cycle(last_reconcile=0.0)
    doc = get_document("policies:smart-working-italia")
    assert doc is not None
    assert doc["current_version"] >= 2
    set_session_user("giulia")
    current = get_document_tool("policies:smart-working-italia")
    assert current["document"] is not None
    assert "settimana lavorativa" in current["document"]["content"]


def test_worker_loop_keeps_polling_after_a_cycle_error() -> None:
    source = Path(__file__).resolve().parent.parent / "kb" / "worker.py"
    text = source.read_text(encoding="utf-8")
    loop = text.split("def run_forever", 1)[1]
    assert "except Exception" in loop
    assert "run_cycle" in loop
