"""MCP server: identity fixed at process start."""

from __future__ import annotations

import os

from mcp.server import MCPServer

from kb.authz import set_session_user
from kb.store import init_db
from kb.tools import (
    describe_capabilities,
    get_document_history,
    get_document_tool,
    query_records,
    search_knowledge,
)

mcp = MCPServer(
    "hr-knowledge",
    instructions=(
        "HR knowledge tools. Answer only from tool results. "
        "Cite title and version. Never ask for a user id."
    ),
)


@mcp.tool(name="search_knowledge")
def search_knowledge_tool(query: str, limit: int = 5) -> dict:
    """Hybrid search over authorized HR knowledge. Returns chunks with citations."""
    return search_knowledge(query, limit)


@mcp.tool(name="get_document")
def get_document_mcp(doc_id: str) -> dict:
    """Return the full current text of a document if the session user may see it."""
    return get_document_tool(doc_id)


@mcp.tool(name="get_document_history")
def get_document_history_tool(doc_id: str) -> dict:
    """Return document versions with date and replacement reason."""
    return get_document_history(doc_id)


@mcp.tool(name="describe_capabilities")
def describe_capabilities_tool() -> dict:
    """List sources and tools available to the session user."""
    return describe_capabilities()


@mcp.tool(name="query_records")
def query_records_tool(employee_id: str = "") -> dict:
    """Live-read remaining leave, salary, and contract fields. Not the company vacation policy.

    Empty employee_id returns the session user's contract. HR may pass another
    employee id or display name.
    """
    return query_records(employee_id)


def main() -> None:
    init_db()
    # Identity is fixed for the process. Tools never take a user id argument.
    user_id = os.environ.get("KB_USER_ID")
    if not user_id:
        raise SystemExit("KB_USER_ID must be set before the MCP server starts")
    set_session_user(user_id)
    mcp.run()


if __name__ == "__main__":
    main()
