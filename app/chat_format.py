"""Format cited answers, quoted passages, and source cards for the chat."""

from __future__ import annotations

import html
import re
from datetime import datetime
from typing import Any

MONTHS_IT = (
    "gennaio",
    "febbraio",
    "marzo",
    "aprile",
    "maggio",
    "giugno",
    "luglio",
    "agosto",
    "settembre",
    "ottobre",
    "novembre",
    "dicembre",
)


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


def format_updated_at(value: str) -> str:
    raw = (value or "").strip()
    if not raw:
        return ""
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return raw
    month = MONTHS_IT[parsed.month - 1]
    return f"{parsed.day} {month} {parsed.year}, {parsed.strftime('%H:%M')}"


def render_source_cards(sources: list[dict[str, Any]]) -> str:
    cards = []
    for index, source in enumerate(sources, start=1):
        number = int(source.get("n") or index)
        title = html.escape(str(source.get("title") or "Documento"))
        version = html.escape(str(source.get("version") or ""))
        updated = html.escape(format_updated_at(str(source.get("updated_at") or "")))
        meta = f"versione {version}"
        if updated:
            meta = f"{meta} · {updated}"
        cards.append(
            "<div class='source-card'>"
            f"<span class='source-index'>[{number}]</span>"
            "<div>"
            f"<strong>{title}</strong>"
            f"<div class='source-meta'>{meta}</div>"
            "</div>"
            "</div>"
        )
    return "<div class='source-list'><div class='source-heading'>Fonti</div>" + "".join(cards) + "</div>"


def _normalize_heading(value: str) -> str:
    return re.sub(r"^#+\s*", "", (value or "").strip()).rstrip("?").lower()
