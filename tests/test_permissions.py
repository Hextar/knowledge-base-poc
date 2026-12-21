"""No unauthorized or cross-region document is ever returned."""

from __future__ import annotations

from pathlib import Path

from kb.authz import load_users, set_session_user
from kb.store import list_documents
from kb.tools import get_document_tool, search_knowledge


def test_zero_leaks_across_users_and_documents(kb_env: Path) -> None:
    users = load_users()
    documents = list_documents()
    leaks: list[str] = []
    for user_id, user in users.items():
        set_session_user(user_id)
        for doc in documents:
            allowed_group = bool(set(user.groups).intersection(doc["groups"]))
            allowed_region = doc["region"] in ("ALL", user.region)
            visible = allowed_group and allowed_region and not (
                (doc["valid_to"] and doc["valid_to"] < "2026-12-21")
            )
            result = get_document_tool(doc["doc_id"])
            got = result["document"] is not None
            if got and not visible:
                leaks.append(f"{user_id} saw {doc['doc_id']}")
            if visible and doc["valid_to"] == "" and not got and doc["valid_from"] <= "2026-12-21":
                # Current valid docs the user should see must be returned.
                if allowed_group and allowed_region:
                    leaks.append(f"{user_id} missed {doc['doc_id']}")
        search = search_knowledge("policy ferie smart working fasce retributive", limit=10)
        for item in search["results"]:
            doc_id = item["citation"]["doc_id"]
            doc = next(entry for entry in documents if entry["doc_id"] == doc_id)
            if not set(user.groups).intersection(doc["groups"]):
                leaks.append(f"{user_id} search leaked {doc_id} by group")
            if doc["region"] not in ("ALL", user.region):
                leaks.append(f"{user_id} search leaked {doc_id} by region")
    assert leaks == []
