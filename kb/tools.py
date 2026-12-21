"""The four MCP tools. Identity comes from the session, never from arguments."""

from __future__ import annotations

from datetime import date
from typing import Any

import re

from kb.authz import current_user, denial_reason, final_check, load_users
from kb.conflicts import apply_conflicts
from kb.search import belongs_to_current_version, hybrid_search
from kb.store import get_document, get_version, list_documents, list_versions, write_audit


def _today() -> str:
    return date.today().isoformat()


TOKEN = re.compile(r"[a-zàèéìòù0-9]{3,}", re.IGNORECASE)
STOPWORDS = {
    "the", "and", "for", "how", "can", "you", "are", "what", "with", "from",
    "che", "chi", "come", "cosa", "dove", "per", "posso", "fare", "una", "del",
    "della", "dei", "sono", "quanti", "quale", "qual", "mio", "mia",
}


def _tokens(text: str) -> set[str]:
    return {
        match.group(0).lower()
        for match in TOKEN.finditer(text)
        if match.group(0).lower() not in STOPWORDS
    }


def _lexical_score(query: str, row: dict[str, Any]) -> int:
    query_tokens = _tokens(query)
    text = f"{row.get('title', '')} {row.get('section', '')} {row.get('body', '')}"
    return len(query_tokens & _tokens(text))


def _citation(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "doc_id": row["doc_id"],
        "title": row["title"],
        "version": row["version"],
        "updated_at": row.get("updated_at") or "",
        "source": row.get("source") or "",
        "section": row.get("section") or "",
        "chunk_id": row.get("chunk_id") or "",
    }


def search_knowledge(query: str, limit: int = 5) -> dict[str, Any]:
    user = current_user()
    discarded: list[dict[str, Any]] = []
    returned: list[dict[str, Any]] = []
    if user is None:
        write_audit("anonymous", "search_knowledge", query, [], [{"reason": "permissions"}])
        return {"results": [], "discarded": [{"reason": "permissions"}]}

    candidates = hybrid_search(query, user.region, list(user.groups), _today(), limit=max(limit * 6, 24))
    visible: list[dict[str, Any]] = []
    for row in candidates:
        doc = get_document(row["doc_id"])
        record = dict(row)
        if doc:
            record.update(
                {
                    "groups": doc["groups"],
                    "region": doc["region"],
                    "valid_from": doc["valid_from"],
                    "valid_to": doc["valid_to"],
                    "deleted": doc["deleted"],
                    "version": doc["current_version"],
                    "title": doc["title"],
                    "authority": doc["authority"],
                    "supersedes": doc["supersedes"],
                    "effective_date": doc["effective_date"],
                    "country": doc["country"],
                    "scope": doc["scope"],
                    "updated_at": doc["updated_at"],
                }
            )
        if not belongs_to_current_version(row):
            discarded.append({"doc_id": row["doc_id"], "reason": "stale_version"})
            continue
        reason = denial_reason(user, record)
        if reason:
            discarded.append({"doc_id": row["doc_id"], "reason": reason})
            continue
        if not final_check(user, record):
            discarded.append({"doc_id": row["doc_id"], "reason": "permissions"})
            continue
        visible.append(record)

    visible.sort(key=lambda row: _lexical_score(query, row), reverse=True)
    ranked = apply_conflicts(visible, _today())
    ranked.sort(key=lambda row: _lexical_score(query, row), reverse=True)
    # Drop superseded documents even if the validity filter already ran.
    superseded = {
        doc["supersedes"]
        for doc in list_documents()
        if doc.get("supersedes") and not doc["deleted"]
    }
    filtered: list[dict[str, Any]] = []
    for row in ranked:
        if row["doc_id"] in superseded:
            discarded.append({"doc_id": row["doc_id"], "reason": "superseded"})
            continue
        if _lexical_score(query, row) <= 0:
            continue
        filtered.append(row)

    seen_discarded = {(item.get("doc_id"), item.get("reason")) for item in discarded}
    for doc in list_documents():
        reason = denial_reason(user, doc)
        if not reason:
            continue
        key = (doc["doc_id"], reason)
        if key in seen_discarded:
            continue
        discarded.append({"doc_id": doc["doc_id"], "reason": reason})
        seen_discarded.add(key)

    for row in filtered[:limit]:
        if not final_check(user, row):
            discarded.append({"doc_id": row["doc_id"], "reason": "permissions"})
            continue
        returned.append(
            {
                "text": row.get("body") or row.get("text") or "",
                "citation": _citation(row),
                "conflict_notes": row.get("conflict_notes") or [],
                "scope": row.get("scope"),
                "region": row.get("region"),
            }
        )

    write_audit(
        user.user_id,
        "search_knowledge",
        query,
        [item["citation"]["doc_id"] for item in returned],
        discarded,
    )
    return {"results": returned, "discarded": discarded}


def get_document_tool(doc_id: str) -> dict[str, Any]:
    user = current_user()
    discarded: list[dict[str, Any]] = []
    doc = get_document(doc_id)
    if user is None or doc is None:
        discarded.append({"doc_id": doc_id, "reason": "permissions" if user is None else "missing"})
        write_audit(user.user_id if user else "anonymous", "get_document", doc_id, [], discarded)
        return {"document": None, "discarded": discarded}
    reason = denial_reason(user, doc)
    if reason or not final_check(user, doc):
        discarded.append({"doc_id": doc_id, "reason": reason or "permissions"})
        write_audit(user.user_id, "get_document", doc_id, [], discarded)
        return {"document": None, "discarded": discarded}
    version = get_version(doc_id, int(doc["current_version"]))
    write_audit(user.user_id, "get_document", doc_id, [doc_id], [])
    return {
        "document": {
            "doc_id": doc_id,
            "title": doc["title"],
            "version": doc["current_version"],
            "updated_at": doc["updated_at"],
            "content": version["content"] if version else "",
            "source": doc["source"],
        },
        "discarded": [],
    }


def get_document_history(doc_id: str) -> dict[str, Any]:
    user = current_user()
    discarded: list[dict[str, Any]] = []
    doc = get_document(doc_id)
    if user is None or doc is None:
        discarded.append({"doc_id": doc_id, "reason": "permissions" if user is None else "missing"})
        write_audit(
            user.user_id if user else "anonymous",
            "get_document_history",
            doc_id,
            [],
            discarded,
        )
        return {"history": [], "discarded": discarded}
    # History is visible if the user can see the current document, or could see a past version's groups.
    reason = denial_reason(user, {**doc, "deleted": False, "valid_to": ""})
    if doc["deleted"]:
        reason = reason or "deleted"
    if reason or not final_check(user, {**doc, "deleted": False}):
        discarded.append({"doc_id": doc_id, "reason": reason or "permissions"})
        write_audit(user.user_id, "get_document_history", doc_id, [], discarded)
        return {"history": [], "discarded": discarded}
    versions = []
    for item in list_versions(doc_id):
        versions.append(
            {
                "version": item["version"],
                "title": item["title"],
                "created_at": item["created_at"],
                "reason": item["reason"],
                "content_hash": item["content_hash"],
            }
        )
    write_audit(user.user_id, "get_document_history", doc_id, [doc_id], [])
    return {"history": versions, "discarded": []}


def describe_capabilities() -> dict[str, Any]:
    user = current_user()
    if user is None:
        write_audit("anonymous", "describe_capabilities", "", [], [{"reason": "permissions"}])
        return {"user": None, "sources": [], "tools": []}
    visible_sources = sorted({doc["source"] for doc in list_documents() if final_check(user, doc)})
    payload = {
        "user": {
            "user_id": user.user_id,
            "display_name": user.display_name,
            "region": user.region,
            "groups": list(user.groups),
        },
        "sources": visible_sources,
        "tools": [
            "search_knowledge",
            "get_document",
            "get_document_history",
            "describe_capabilities",
        ],
        "known_users": sorted(load_users()),
    }
    write_audit(user.user_id, "describe_capabilities", "", visible_sources, [])
    return payload
