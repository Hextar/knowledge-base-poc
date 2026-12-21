"""Requirement 5.1.6: a paused source is visible in the console."""

from __future__ import annotations

from pathlib import Path

CONSOLE = Path(__file__).resolve().parent.parent / "app" / "console" / "app.py"


def test_paused_source_shows_a_paused_badge_beside_the_name() -> None:
    from app.console.status import source_status_label

    paused = source_status_label("policies", paused=True)
    active = source_status_label("faq", paused=False)

    assert paused.startswith("policies")
    assert ":red-badge[paused]" in paused
    assert active == "faq"
    assert "paused" not in active
    assert "badge" not in active


def test_console_renders_source_names_with_status_labels() -> None:
    source = CONSOLE.read_text(encoding="utf-8")
    assert "source_status_label" in source
    assert 'st.write({name: source_state(name)' not in source
