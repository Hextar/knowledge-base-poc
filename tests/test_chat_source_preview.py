"""Requirement 5.3 / 5.5: clicking a source opens a fail-closed read-only preview."""

from __future__ import annotations

from pathlib import Path

from app.chat.preview import load_source_preview
from kb.authz import set_session_user
from tests.employee_fixtures import write_employees

ROOT = Path(__file__).resolve().parent.parent
CHAT = ROOT / "app" / "chat" / "app.py"


def test_preview_returns_the_authorized_document(kb_env: Path) -> None:
    preview = load_source_preview("giulia", "policies:smart-working-italia")
    document = preview["document"]
    assert document is not None
    assert document["title"] == "Policy smart working Italia"
    assert "3 giorni" in document["content"]
    assert "groups:" not in document["content"]
    assert preview["denied"] is False


def test_preview_hides_other_faq_answers(kb_env: Path) -> None:
    preview = load_source_preview("giulia", "faq:faq-lavoro-estero")
    document = preview["document"]
    assert document is not None
    assert "10 giorni" in document["content"]
    assert "How many remote work days" not in document["content"]
    assert "faq.json" not in document["content"]


def test_preview_fail_closed_for_permissions_and_region(kb_env: Path) -> None:
    salary = load_source_preview("giulia", "policies:fasce-retributive")
    assert salary["document"] is None
    assert salary["denied"] is True
    italy_for_liam = load_source_preview("liam", "policies:smart-working-italia")
    assert italy_for_liam["document"] is None
    assert italy_for_liam["denied"] is True


def test_preview_shows_own_live_contract_and_hides_others(kb_env: Path) -> None:
    write_employees(kb_env)
    own = load_source_preview("giulia", "employees:giulia")
    assert own["document"] is not None
    assert "12" in own["document"]["content"]
    other = load_source_preview("giulia", "employees:liam")
    assert other["document"] is None
    assert other["denied"] is True
    hr = load_source_preview("sara", "employees:liam")
    assert hr["document"] is not None
    assert "8" in hr["document"]["content"]


def test_preview_fail_closed_without_identity(kb_env: Path) -> None:
    set_session_user(None)
    preview = load_source_preview("", "policies:smart-working-italia")
    assert preview["document"] is None
    assert preview["denied"] is True


def test_chat_opens_a_readonly_source_dialog() -> None:
    source = CHAT.read_text(encoding="utf-8")
    assert "load_source_preview" in source
    assert "@st.dialog" in source or "st.dialog" in source
    assert "st.text_area" not in source
    assert "disabled=True" in source or "sola lettura" in source.lower() or "readonly" in source.lower()
    assert "document.get(\"title\")" in source or "document.get('title')" in source
