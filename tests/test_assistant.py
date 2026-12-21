"""Requirement 5.4: answers cite sources and refuse to invent when none exist."""

from __future__ import annotations

from pathlib import Path

from agent.hr_assistant import ask
from tests.employee_fixtures import write_employees


def test_assistant_cites_title_and_version(kb_env: Path) -> None:
    result = ask("giulia", "Quanti giorni di smart working posso fare?")
    assert result["sources"]
    top = result["sources"][0]
    assert top["title"]
    assert top["version"] >= 1
    assert "[1]" in result["answer"]
    assert "3 giorni" in result["answer"]


def test_assistant_says_when_no_source_exists(kb_env: Path) -> None:
    result = ask("giulia", "Qual è la ricetta della pizza margherita aziendale?")
    assert result["sources"] == []
    assert "fonte" in result["answer"].lower() or "knowledge" in result["answer"].lower()


def test_assistant_answers_remaining_leave_from_the_live_record(kb_env: Path) -> None:
    write_employees(kb_env)
    result = ask("giulia", "Quanto giorni di ferie ho a disposizione?")
    assert result["sources"]
    top = result["sources"][0]
    assert top["doc_id"] == "employees:giulia"
    assert "12" in result["answer"]
    assert "8" not in result["answer"]
    assert "[1]" in result["answer"]
