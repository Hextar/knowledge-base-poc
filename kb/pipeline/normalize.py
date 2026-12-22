"""Turn source records into the canonical document."""

from __future__ import annotations

from typing import Any

import frontmatter

from kb.models import CanonicalDocument, content_hash, make_doc_id

FAQ_REGION_BY_COUNTRY = {
    "ALL": "ALL",
    "IT": "EU",
    "CA": "CA",
}


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return [str(item) for item in value]


def _as_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def from_policy(path: str, raw: str) -> CanonicalDocument:
    parsed = frontmatter.loads(raw)
    meta = parsed.metadata
    source_id = _as_str(meta.get("id") or path.rsplit("/", 1)[-1].removesuffix(".md"))
    body = parsed.content.strip()
    region = _as_str(meta.get("region") or "ALL")
    country = _as_str(meta.get("country") or "ALL")
    return CanonicalDocument(
        doc_id=make_doc_id("policies", source_id),
        source="policies",
        source_id=source_id,
        title=_as_str(meta.get("title") or source_id),
        content=body,
        content_hash=content_hash(body),
        scope=_as_str(meta.get("scope") or "general"),
        region=region,
        country=country,
        groups=_as_list(meta.get("groups") or ["employees"]),
        valid_from=_as_str(meta.get("valid_from")),
        valid_to=_as_str(meta.get("valid_to")),
        effective_date=_as_str(meta.get("effective_date") or meta.get("valid_from")),
        supersedes=_as_str(meta.get("supersedes")),
        authority=int(meta.get("authority") or 10),
        language=_as_str(meta.get("language") or "it"),
        original_path=path,
    )


def from_faq(item: dict[str, Any]) -> CanonicalDocument:
    source_id = str(item["id"])
    question = str(item.get("question") or "").strip()
    answer = str(item.get("answer") or "").strip()
    body = f"## {question}\n\n{answer}".strip()
    country = str(item.get("country") or "ALL")
    # FAQ items often omit region; map country to the matching region.
    region = str(item.get("region") or FAQ_REGION_BY_COUNTRY.get(country, country))
    return CanonicalDocument(
        doc_id=make_doc_id("faq", source_id),
        source="faq",
        source_id=source_id,
        title=question or source_id,
        content=body,
        content_hash=content_hash(body),
        scope=str(item.get("scope") or "general"),
        region=region,
        country=country,
        groups=_as_list(item.get("groups") or ["employees"]),
        valid_from=str(item.get("valid_from") or ""),
        valid_to=str(item.get("valid_to") or ""),
        effective_date=str(item.get("effective_date") or item.get("valid_from") or ""),
        supersedes=str(item.get("supersedes") or ""),
        authority=int(item.get("authority") or 5),
        language=str(item.get("language") or "it"),
        original_path="faq.json",
        extra={"question": question, "answer": answer},
    )
