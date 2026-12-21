"""Console layout: sources, groups, event log, and source status live in tabs."""

from __future__ import annotations

from pathlib import Path

CONSOLE = Path(__file__).resolve().parent.parent / "app" / "console.py"


def test_console_primary_tabs_separate_sources_groups_events_and_status() -> None:
    source = CONSOLE.read_text(encoding="utf-8")
    assert '["FONTI", "GRUPPO UTENTI", "REGISTRO EVENTI", "STATO DELLE FONTI"]' in source
    assert '["Policy", "FAQ"]' in source
    assert "Utenti e gruppi" not in source
    assert "Registro eventi" not in source
    assert "Stato delle fonti" not in source
    assert "st.columns([1.4, 1]" not in source
