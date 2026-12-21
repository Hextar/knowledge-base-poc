"""Console layout: sources, groups, event log, and source status live in tabs."""

from __future__ import annotations

from pathlib import Path

CONSOLE = Path(__file__).resolve().parent.parent / "app" / "console" / "app.py"


def test_console_primary_tabs_separate_sources_groups_events_and_status() -> None:
    source = CONSOLE.read_text(encoding="utf-8")
    assert '["FONTI", "GRUPPO UTENTI", "REGISTRO EVENTI", "STATO DELLE FONTI"]' in source
    assert '["Policy", "FAQ", "Contratti"]' in source
    assert "Utenti e gruppi" not in source
    assert "Registro eventi" not in source
    assert "Stato delle fonti" not in source
    assert "st.columns([1.4, 1]" not in source


def test_source_status_is_shown_beside_each_source_and_in_the_status_tab() -> None:
    source = CONSOLE.read_text(encoding="utf-8")
    assert "source_status_label" in source
    assert 'source_state("policies")' in source or "source_state(name)" in source
    assert "Esegui riconciliazione" in source
    assert "Conferma cancellazione di massa" in source
    assert "REGISTRO EVENTI" in source
