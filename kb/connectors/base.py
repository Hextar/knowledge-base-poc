"""Shared polling helpers."""

from __future__ import annotations

from kb.models import CanonicalDocument, metadata_hash
from kb.store import get_connector_index, has_pending_event, publish_event


def emit_upsert(doc: CanonicalDocument, payload: dict) -> str | None:
    """Queue a create or update unless the document is unchanged or already pending."""
    if has_pending_event(doc.doc_id):
        return None
    previous = get_connector_index(doc.source, doc.source_id)
    meta = metadata_hash(doc.metadata_payload())
    if previous is None:
        event_type = "create"
    elif previous["content_hash"] == doc.content_hash and previous["metadata_hash"] == meta:
        return None
    else:
        event_type = "update"
    publish_event(doc.doc_id, doc.source, event_type, payload)
    return event_type
