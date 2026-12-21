"""Summaries of MCP tool traces shown inside each chat answer."""

from __future__ import annotations

from typing import Any


def summarize_tool_call(entry: dict[str, Any]) -> dict[str, Any]:
    payload = entry.get("payload") or {}
    discarded = list(payload.get("discarded") or [])
    reasons: dict[str, int] = {}
    for item in discarded:
        reason = str(item.get("reason") or "unknown")
        reasons[reason] = reasons.get(reason, 0) + 1
    return {
        "tool": str(entry.get("tool") or "unknown"),
        "returned": _returned_count(payload),
        "discarded": len(discarded),
        "reasons": reasons,
    }


def _returned_count(payload: dict[str, Any]) -> int:
    if "results" in payload:
        return len(payload.get("results") or [])
    if "document" in payload:
        return 1 if payload.get("document") else 0
    if "history" in payload:
        return len(payload.get("history") or [])
    if "sources" in payload:
        return len(payload.get("sources") or [])
    return 0
