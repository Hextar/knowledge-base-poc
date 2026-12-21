"""MCP tools: identity is never a tool argument. Live HR values use query_records."""

from __future__ import annotations

import inspect

from kb import mcp_server


TOOL_FUNCS = {
    "search_knowledge": mcp_server.search_knowledge_tool,
    "get_document": mcp_server.get_document_mcp,
    "get_document_history": mcp_server.get_document_history_tool,
    "describe_capabilities": mcp_server.describe_capabilities_tool,
    "query_records": mcp_server.query_records_tool,
}


def test_mcp_exposes_the_named_tools() -> None:
    assert set(TOOL_FUNCS) == {
        "search_knowledge",
        "get_document",
        "get_document_history",
        "describe_capabilities",
        "query_records",
    }


def test_tool_arguments_never_include_identity() -> None:
    forbidden = {"user", "user_id", "username", "identity", "groups", "region"}
    for name, func in TOOL_FUNCS.items():
        params = set(inspect.signature(func).parameters)
        leaked = params & forbidden
        assert not leaked, f"{name} exposes identity arguments: {leaked}"
