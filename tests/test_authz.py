"""Requirement 5.3: fail closed, session identity, final permission check."""

from __future__ import annotations

from pathlib import Path

from kb.authz import User, denial_reason, final_check, history_denial_reason, set_session_user
from kb.tools import get_document_tool, search_knowledge


GIULIA = User("giulia", "Giulia", "dipendente", "IT", "EU", ("employees",))
LIAM = User("liam", "Liam", "dipendente", "CA", "CA", ("employees",))
SARA = User("sara", "Sara", "hr", "IT", "EU", ("employees", "hr"))


def test_missing_identity_is_denied() -> None:
    record = {"groups": ["employees"], "region": "EU", "deleted": False}
    assert denial_reason(None, record) == "permissions"
    assert final_check(None, record) is False


def test_group_and_region_checks() -> None:
    salary = {"groups": ["hr"], "region": "EU", "deleted": False, "valid_from": "", "valid_to": ""}
    italy = {"groups": ["employees"], "region": "EU", "deleted": False, "valid_from": "", "valid_to": ""}
    canada = {"groups": ["employees"], "region": "CA", "deleted": False, "valid_from": "", "valid_to": ""}
    assert denial_reason(GIULIA, salary) == "permissions"
    assert denial_reason(SARA, salary) is None
    assert denial_reason(LIAM, italy) == "region"
    assert denial_reason(GIULIA, canada) == "region"
    assert denial_reason(GIULIA, italy) is None


def test_history_ignores_expiry_but_keeps_group_and_region_checks() -> None:
    expired = {
        "groups": ["employees"],
        "region": "EU",
        "deleted": False,
        "valid_from": "2023-01-01",
        "valid_to": "2024-12-31",
    }
    deleted = {**expired, "deleted": True, "valid_to": ""}
    salary = {**expired, "groups": ["hr"], "valid_to": ""}
    canada = {**expired, "region": "CA", "valid_to": ""}
    assert history_denial_reason(GIULIA, expired, today="2026-12-21") is None
    assert history_denial_reason(GIULIA, deleted, today="2026-12-21") == "deleted"
    assert history_denial_reason(GIULIA, salary, today="2026-12-21") == "permissions"
    assert history_denial_reason(GIULIA, canada, today="2026-12-21") == "region"
    assert history_denial_reason(None, expired) == "permissions"


def test_expired_document_is_denied_for_validity() -> None:
    old = {
        "groups": ["employees"],
        "region": "EU",
        "deleted": False,
        "valid_from": "2023-01-01",
        "valid_to": "2024-12-31",
    }
    assert denial_reason(GIULIA, old, today="2026-12-21") == "validity"


def test_tools_fail_closed_without_session(kb_env: Path) -> None:
    set_session_user(None)
    search = search_knowledge("smart working")
    assert search["results"] == []
    assert search["discarded"][0]["reason"] == "permissions"
    document = get_document_tool("policies:smart-working-italia")
    assert document["document"] is None


def test_giulia_cannot_read_salary_bands(kb_env: Path) -> None:
    set_session_user("giulia")
    result = get_document_tool("policies:fasce-retributive")
    assert result["document"] is None
    assert result["discarded"][0]["reason"] == "permissions"


def test_sara_search_returns_the_salary_band_figures(kb_env: Path) -> None:
    set_session_user("sara")
    result = search_knowledge("Quali sono le fasce retributive?", limit=5)
    text = "\n".join(item["text"] for item in result["results"])
    assert "32.000" in text
    assert "68.000" in text
    assert {item["citation"]["doc_id"] for item in result["results"]} == {
        "policies:fasce-retributive"
    }

    set_session_user("giulia")
    hidden = search_knowledge("Quali sono le fasce retributive?", limit=5)
    hidden_text = "\n".join(item["text"] for item in hidden["results"])
    assert "32.000" not in hidden_text
    assert any(
        item.get("doc_id") == "policies:fasce-retributive" and item.get("reason") == "permissions"
        for item in hidden["discarded"]
    )
