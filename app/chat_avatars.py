"""Mocked chat avatars. Identity still comes from the session, not from these files."""

from __future__ import annotations

import hashlib
import tempfile
from pathlib import Path

AVATARS_DIR = Path(__file__).resolve().parent / "avatars"
ASSISTANT_AVATAR = AVATARS_DIR / "assistant.svg"


def assistant_avatar() -> str:
    return str(ASSISTANT_AVATAR)


def avatar_for_user(user_id: str, fallback_dir: Path | None = None) -> str:
    mocked = AVATARS_DIR / f"{user_id}.svg"
    if mocked.is_file():
        return str(mocked)
    return str(_write_fallback_avatar(user_id, fallback_dir))


def _write_fallback_avatar(user_id: str, fallback_dir: Path | None) -> Path:
    directory = fallback_dir or Path(tempfile.gettempdir()) / "kb-chat-avatars"
    directory.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(user_id.encode("utf-8")).hexdigest()[:12]
    path = directory / f"{digest}.svg"
    if not path.exists():
        path.write_text(_fallback_svg(user_id), encoding="utf-8")
    return path


def _fallback_svg(user_id: str) -> str:
    initial = (user_id[:1] or "?").upper()
    hue = int(hashlib.sha256(user_id.encode("utf-8")).hexdigest()[:2], 16)
    fill = f"hsl({hue} 35% 38%)"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" role="img" '
        f'aria-label="{user_id}">'
        f'<circle cx="64" cy="64" r="64" fill="{fill}"/>'
        f'<text x="64" y="78" text-anchor="middle" font-size="52" '
        f'font-family="Georgia, serif" fill="#f6f1e8">{initial}</text>'
        f"</svg>\n"
    )
