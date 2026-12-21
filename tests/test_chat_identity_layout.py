"""The session avatar sits next to the user selector, not in a wide empty column."""

from __future__ import annotations

from pathlib import Path

CHAT = Path(__file__).resolve().parent.parent / "app" / "chat" / "app.py"


def test_identity_avatar_column_is_only_as_wide_as_the_avatar() -> None:
    source = CHAT.read_text(encoding="utf-8")
    assert "[0.7, 4.3]" not in source
    assert 'key="identity-row"' in source
    assert "st-key-identity-row" in source
    assert "flex: 0 0 56px" in source


def test_identity_label_is_vertically_centered_with_the_avatar() -> None:
    source = CHAT.read_text(encoding="utf-8")
    assert "min-height: 56px" in source
    assert "stMarkdownContainer" in source
    assert "align-items: center" in source
