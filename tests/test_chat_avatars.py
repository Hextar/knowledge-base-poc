"""Chat frontend shows a mocked avatar for each session user."""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
USERS = ROOT / "data" / "users.yaml"
CHAT = ROOT / "app" / "chat" / "app.py"


def _seed_user_ids() -> list[str]:
    raw = yaml.safe_load(USERS.read_text(encoding="utf-8")) or {}
    return list((raw.get("users") or {}).keys())


def test_each_seed_user_has_a_distinct_mocked_avatar() -> None:
    from app.chat.avatars import avatar_for_user

    user_ids = _seed_user_ids()
    assert user_ids, "users.yaml must list the demo users"
    paths = [Path(avatar_for_user(user_id)) for user_id in user_ids]
    for path in paths:
        assert path.is_file(), f"missing mocked avatar {path}"
        assert path.suffix == ".svg"
        assert "<svg" in path.read_text(encoding="utf-8")
    contents = [path.read_text(encoding="utf-8") for path in paths]
    assert len(set(contents)) == len(contents)


def test_unknown_user_gets_a_fallback_avatar(tmp_path: Path) -> None:
    from app.chat.avatars import avatar_for_user

    path = Path(avatar_for_user("nuovo-utente", fallback_dir=tmp_path))
    assert path.is_file()
    svg = path.read_text(encoding="utf-8")
    assert "<svg" in svg
    assert "N" in svg


def test_assistant_has_a_mocked_avatar() -> None:
    from app.chat.avatars import assistant_avatar

    path = Path(assistant_avatar())
    assert path.is_file()
    assert "<svg" in path.read_text(encoding="utf-8")


def test_chat_frontend_uses_mocked_avatars() -> None:
    source = CHAT.read_text(encoding="utf-8")
    assert "avatar_for_user" in source
    assert "assistant_avatar" in source
    assert 'avatar=avatar_for_user(' in source or "avatar=avatar_for_user(" in source
    assert "avatar=assistant_avatar()" in source
