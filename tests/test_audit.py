"""Requirement 5.3.3: every tool call is audited with returned and discarded docs."""

from __future__ import annotations

from pathlib import Path

from kb.authz import set_session_user
from kb.store import list_audit
from kb.tools import get_document_tool, search_knowledge


def test_search_audit_records_user_tool_and_discards(kb_env: Path) -> None:
    set_session_user("liam")
    search_knowledge("How many remote work days can I take?")
    rows = list_audit(user_id="liam", limit=1)
    assert rows
    latest = rows[0]
    assert latest["tool"] == "search_knowledge"
    assert latest["user_id"] == "liam"
    discarded = {item["doc_id"]: item["reason"] for item in latest["discarded"]}
    assert discarded.get("policies:smart-working-italia") == "region"


def test_permission_denial_is_audited(kb_env: Path) -> None:
    set_session_user("giulia")
    get_document_tool("policies:fasce-retributive")
    rows = list_audit(user_id="giulia", limit=1)
    assert rows[0]["tool"] == "get_document"
    assert rows[0]["returned"] == []
    assert rows[0]["discarded"][0]["reason"] == "permissions"
