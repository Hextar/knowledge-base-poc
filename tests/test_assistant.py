"""Requirement 5.4: answers cite sources and refuse to invent when none exist."""

from __future__ import annotations

from pathlib import Path

from agent.hr_assistant import ask


def test_assistant_cites_title_and_version(kb_env: Path) -> None:
    result = ask("giulia", "Quanti giorni di smart working posso fare?")
    assert result["sources"]
    top = result["sources"][0]
    assert top["title"]
    assert top["version"] >= 1
    assert top["title"] in result["answer"]
    assert f"v{top['version']}" in result["answer"] or f"versione {top['version']}" in result["answer"]
    assert "3 giorni" in result["answer"]


def test_assistant_says_when_no_source_exists(kb_env: Path) -> None:
    result = ask("giulia", "Qual è la ricetta della pizza margherita aziendale?")
    assert result["sources"] == []
    assert "fonte" in result["answer"].lower() or "knowledge" in result["answer"].lower()
