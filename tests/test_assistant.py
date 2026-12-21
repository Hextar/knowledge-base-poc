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


def test_assistant_answers_remaining_leave_from_the_live_record(
    kb_env: Path, monkeypatch
) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    write_employees(kb_env)
    result = ask("giulia", "Quanto giorni di ferie ho a disposizione?")
    answer = result["answer"]
    lead = answer.split(">", 1)[0]
    assert result["sources"]
    assert result["sources"][0]["doc_id"] == "employees:giulia"
    assert "12" in lead
    assert "ferie" in lead.lower()
    assert "8" not in answer
    assert "42000" not in answer
    assert "Stipendio" not in answer
    assert "[1]" in answer


def test_assistant_answers_monthly_salary_without_dumping_the_contract(
    kb_env: Path, monkeypatch
) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    write_employees(kb_env)
    result = ask("giulia", "quale' il mio stipendio mensile?")
    answer = result["answer"]
    lead = answer.split(">", 1)[0]
    assert result["sources"]
    assert result["sources"][0]["doc_id"] == "employees:giulia"
    assert "3.500" in lead or "3500" in lead
    assert "mensile" in lead.lower()
    assert "[1]" in answer
    assert "Giorni di ferie" not in answer
    assert "Data di inizio" not in answer
    assert "Ruolo:" not in answer
    assert "##" not in answer
    assert "rimborsi" not in answer.lower()

