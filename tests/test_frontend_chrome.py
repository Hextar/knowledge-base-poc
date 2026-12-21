"""Both frontends hide the Streamlit header: Deploy, menu, and toolbar."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTENDS = (ROOT / "app" / "chat" / "app.py", ROOT / "app" / "console" / "app.py")


def test_frontends_hide_the_streamlit_header() -> None:
    for path in FRONTENDS:
        source = path.read_text(encoding="utf-8")
        assert 'data-testid="stHeader"' in source, f"{path.name} does not hide the Streamlit header"
        assert "display: none" in source or "visibility: hidden" in source


def test_streamlit_toolbar_is_minimal() -> None:
    config = ROOT / ".streamlit" / "config.toml"
    assert config.exists()
    text = config.read_text(encoding="utf-8")
    assert 'toolbarMode = "minimal"' in text


def test_frontends_put_the_project_root_first_on_sys_path() -> None:
    for path in FRONTENDS:
        source = path.read_text(encoding="utf-8")
        assert "sys.path.remove" in source, (
            f"{path.name} must move the project root to the front of sys.path "
            "so app/chat/app.py does not shadow the app package"
        )
        assert "sys.path.insert(0" in source
