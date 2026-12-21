"""Labels for source status in the admin console."""

from __future__ import annotations


def source_status_label(source: str, paused: bool) -> str:
    if paused:
        return f"{source} :red-badge[paused]"
    return source
