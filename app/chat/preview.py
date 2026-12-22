"""Read-only source preview for the chat, gated by the session identity."""

from __future__ import annotations

from typing import Any

from kb.authz import set_session_user
from kb.tools import get_document_tool


def load_source_preview(user_id: str, doc_id: str) -> dict[str, Any]:
    # The preview uses the same permission check as the MCP get_document tool.
    set_session_user(user_id or None)
    result = get_document_tool(doc_id)
    document = result.get("document")
    if not document:
        return {
            "document": None,
            "denied": True,
            "discarded": list(result.get("discarded") or []),
        }
    return {"document": document, "denied": False, "discarded": []}
