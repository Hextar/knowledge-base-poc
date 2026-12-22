"""MCP tools. Identity comes from the session, never from arguments."""

from __future__ import annotations

from datetime import date
from typing import Any

import re

from kb.authz import (
    User,
    current_user,
    denial_reason,
    employee_denial_reason,
    employee_final_check,
    final_check,
    history_denial_reason,
    history_final_check,
)
from kb.conflicts import apply_conflicts
from kb.connectors.employees import (
    SOURCE as EMPLOYEE_SOURCE,
    format_record,
    get_record,
    load_records,
    record_doc_id,
    resolve_employee_ref,
    salary_monthly,
    source_updated_at,
)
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


def _hydrate_candidate(row: dict[str, Any]) -> dict[str, Any]:
    # LanceDB rows carry the chunk; permission fields live on the SQLite document.
    record = dict(row)
    doc = get_document(row["doc_id"])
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
    return record


def _authorize_candidates(
    user: User,
    candidates: list[dict[str, Any]],
    discarded: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    # Fail closed: stale versions and failed permission checks never reach ranking.
    visible: list[dict[str, Any]] = []
    for row in candidates:
        record = _hydrate_candidate(row)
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
    return visible


def _rank_visible(query: str, visible: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # Lexical overlap first, then drop losing documents, then rank the survivors again.
    visible.sort(key=lambda row: _lexical_score(query, row), reverse=True)
    ranked = apply_conflicts(visible, _today())
    ranked.sort(key=lambda row: _lexical_score(query, row), reverse=True)
    return ranked


def _drop_superseded(
    ranked: list[dict[str, Any]],
    discarded: list[dict[str, Any]],
    query: str,
) -> list[dict[str, Any]]:
    # Drop documents a newer policy replaced, and chunks with no query overlap.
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
    return filtered


def _record_hidden_documents(user: User, discarded: list[dict[str, Any]]) -> None:
    # Search prefilters by region and groups, so hidden documents never appear as hits.
    # Record them here so discarded can explain why a source was not used.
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


def _present_results(
    user: User,
    rows: list[dict[str, Any]],
    discarded: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    returned: list[dict[str, Any]] = []
    for row in rows:
        # Last gate: a result that fails here is discarded even if ranking kept it.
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
    return returned


def search_knowledge(query: str, limit: int = 5) -> dict[str, Any]:
    """Hybrid search for the session user.

    Fetch extra candidates, drop stale or unauthorized chunks, resolve conflicts,
    then return at most `limit` results. Hidden documents are listed in discarded.
    """
    user = current_user()
    discarded: list[dict[str, Any]] = []
    if user is None:
        write_audit("anonymous", "search_knowledge", query, [], [{"reason": "permissions"}])
        return {"results": [], "discarded": [{"reason": "permissions"}]}

    # Over-fetch so later filters still leave enough authorized chunks.
    candidates = hybrid_search(query, user.region, list(user.groups), _today(), limit=max(limit * 6, 24))
    visible = _authorize_candidates(user, candidates, discarded)
    ranked = _rank_visible(query, visible)
    filtered = _drop_superseded(ranked, discarded, query)
    _record_hidden_documents(user, discarded)
    returned = _present_results(user, filtered[:limit], discarded)

    write_audit(
        user.user_id,
        "search_knowledge",
        query,
        [item["citation"]["doc_id"] for item in returned],
        discarded,
    )
    return {"results": returned, "discarded": discarded}


def _split_doc_id(doc_id: str) -> tuple[str, str]:
    if ":" not in doc_id:
        return "", doc_id
    source, source_id = doc_id.split(":", 1)
    return source, source_id


def _live_employee_document(employee_id: str) -> dict[str, Any] | None:
    item = get_record(employee_id)
    if item is None:
        return None
    name = str(item.get("display_name") or employee_id)
    return {
        "doc_id": record_doc_id(employee_id),
        "title": f"Contratto di {name}",
        "version": 1,
        "updated_at": source_updated_at(),
        "content": format_record(item),
        "source": "employees",
    }


def _authorized_record(user: User, item: dict[str, Any]) -> dict[str, Any] | None:
    employee_id = str(item.get("id") or "")
    if employee_denial_reason(user, employee_id) or not employee_final_check(user, employee_id):
        return None
    name = str(item.get("display_name") or employee_id)
    text = format_record(item)
    return {
        "employee_id": employee_id,
        "display_name": name,
        "role": item.get("role") or "",
        "country": item.get("country") or "",
        "region": item.get("region") or "",
        "contract_type": item.get("contract_type") or "",
        "start_date": item.get("start_date") or "",
        "salary": item.get("salary"),
        "salary_annual": item.get("salary"),
        "salary_monthly": salary_monthly(item),
        "salary_payments_per_year": 12,
        "salary_currency": item.get("salary_currency") or "",
        "leave_entitlement": item.get("leave_entitlement"),
        "leave_available": item.get("leave_available"),
        "text": text,
        "citation": {
            "doc_id": record_doc_id(employee_id),
            "title": f"Contratto di {name}",
            "version": 1,
            "updated_at": source_updated_at(),
            "source": "employees",
            "section": "Ferie",
            "chunk_id": "",
        },
    }


def query_records(employee_id: str = "") -> dict[str, Any]:
    """Live-read employee contracts. Empty employee_id means the session user.

    Employees may read only their own contract. HR may pass another employee_id.
    """
    user = current_user()
    discarded: list[dict[str, Any]] = []
    if user is None:
        write_audit("anonymous", "query_records", employee_id, [], [{"reason": "permissions"}])
        return {"records": [], "discarded": [{"reason": "permissions"}]}

    raw = (employee_id or "").strip()
    target = (resolve_employee_ref(raw) or raw) if raw else user.user_id
    doc_id = record_doc_id(target)
    reason = employee_denial_reason(user, target)
    if reason or not employee_final_check(user, target):
        discarded.append({"doc_id": doc_id, "reason": reason or "permissions"})
        write_audit(user.user_id, "query_records", target, [], discarded)
        return {"records": [], "discarded": discarded}

    item = get_record(target)
    if item is None:
        discarded.append({"doc_id": doc_id, "reason": "missing"})
        write_audit(user.user_id, "query_records", target, [], discarded)
        return {"records": [], "discarded": discarded}

    record = _authorized_record(user, item)
    if record is None:
        discarded.append({"doc_id": doc_id, "reason": "permissions"})
        write_audit(user.user_id, "query_records", target, [], discarded)
        return {"records": [], "discarded": discarded}

    write_audit(user.user_id, "query_records", target, [doc_id], discarded)
    return {"records": [record], "discarded": discarded}


def _deny_document(user_id: str, doc_id: str, reason: str) -> dict[str, Any]:
    discarded = [{"doc_id": doc_id, "reason": reason}]
    write_audit(user_id, "get_document", doc_id, [], discarded)
    return {"document": None, "discarded": discarded}


def _get_employee_document(user: User | None, doc_id: str, employee_id: str) -> dict[str, Any]:
    if user is None:
        return _deny_document("anonymous", doc_id, "permissions")
    reason = employee_denial_reason(user, employee_id)
    if reason or not employee_final_check(user, employee_id):
        return _deny_document(user.user_id, doc_id, reason or "permissions")
    document = _live_employee_document(employee_id)
    if document is None:
        return _deny_document(user.user_id, doc_id, "missing")
    write_audit(user.user_id, "get_document", doc_id, [doc_id], [])
    return {"document": document, "discarded": []}


def _get_indexed_document(user: User | None, doc_id: str) -> dict[str, Any]:
    doc = get_document(doc_id)
    if user is None or doc is None:
        return _deny_document(
            user.user_id if user else "anonymous",
            doc_id,
            "permissions" if user is None else "missing",
        )
    reason = denial_reason(user, doc)
    if reason or not final_check(user, doc):
        return _deny_document(user.user_id, doc_id, reason or "permissions")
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


def get_document_tool(doc_id: str) -> dict[str, Any]:
    user = current_user()
    source, source_id = _split_doc_id(doc_id)
    if source == EMPLOYEE_SOURCE:
        return _get_employee_document(user, doc_id, source_id)
    return _get_indexed_document(user, doc_id)


def get_document_history(doc_id: str) -> dict[str, Any]:
    """Return version metadata. Expired documents stay visible; deleted ones do not."""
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
    reason = history_denial_reason(user, doc)
    if reason or not history_final_check(user, doc):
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
    if load_records() and employee_final_check(user, user.user_id):
        visible_sources = sorted(set(visible_sources) | {"employees"})
    payload = {
        "user": {
            "user_id": user.user_id,
            "display_name": user.display_name,
        },
        "sources": visible_sources,
        "tools": [
            "search_knowledge",
            "get_document",
            "get_document_history",
            "describe_capabilities",
            "query_records",
        ],
    }
    write_audit(user.user_id, "describe_capabilities", "", visible_sources, [])
    return payload
