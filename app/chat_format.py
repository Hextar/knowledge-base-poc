"""Format cited answers, quoted passages, and source cards for the chat."""

from __future__ import annotations

import re


def quote_passage(text: str, title: str = "", section: str = "") -> str:
    lines = [line.rstrip() for line in (text or "").strip().splitlines()]
    while lines and not lines[0].strip():
        lines.pop(0)
    heading = _normalize_heading(lines[0]) if lines else ""
    skip = {_normalize_heading(title), _normalize_heading(section)} - {""}
    if heading and heading in skip:
        lines = lines[1:]
        while lines and not lines[0].strip():
            lines.pop(0)
    return "\n".join(lines).strip() or (text or "").strip()


def _normalize_heading(value: str) -> str:
    return re.sub(r"^#+\s*", "", (value or "").strip()).rstrip("?").lower()
