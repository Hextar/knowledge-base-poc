"""Requirement 5.5 / journey step 4: console edits groups in users.yaml."""

from __future__ import annotations

from pathlib import Path

from kb.authz import load_users, set_session_user
from kb.tools import get_document_tool

CONSOLE = Path(__file__).resolve().parent.parent / "app" / "console" / "app.py"


def test_console_edits_groups_directly_instead_of_sara_checkbox() -> None:
    source = CONSOLE.read_text(encoding="utf-8")
    assert "Sara appartiene al gruppo hr" not in source
    assert "data_editor" in source
    assert "gruppi" in source
    assert "country_label" in source


def test_saving_groups_updates_users_yaml_and_takes_effect(kb_env: Path) -> None:
    from app.console.users_admin import save_user_groups, users_table

    path = kb_env / "users.yaml"
    rows = users_table(path)
    by_id = {row["id"]: row for row in rows}
    assert set(by_id) >= {"giulia", "liam", "sara"}

    save_user_groups(
        path,
        [
            {"id": "giulia", "gruppi": ["employees"]},
            {"id": "liam", "gruppi": ["employees"]},
            {"id": "sara", "gruppi": ["employees", "hr"]},
        ],
    )
    users = load_users()
    assert users["sara"].groups == ("employees", "hr")
    assert users["giulia"].groups == ("employees",)

    set_session_user("sara")
    visible = get_document_tool("policies:fasce-retributive")
    assert visible["document"] is not None

    save_user_groups(path, [{"id": "sara", "gruppi": ["employees"]}])
    set_session_user("sara")
    hidden = get_document_tool("policies:fasce-retributive")
    assert hidden["document"] is None
    assert hidden["discarded"][0]["reason"] == "permissions"
    assert load_users()["giulia"].display_name == "Giulia"
