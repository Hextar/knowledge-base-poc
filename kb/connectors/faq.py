"""Poll the FAQ JSON export. Deletions are left to the reconciler."""

from __future__ import annotations

import json

from kb.config import faq_path
from kb.connectors.base import emit_upsert
from kb.pipeline.normalize import from_faq
from kb.store import source_state, touch_poll

SOURCE = "faq"


def load_items() -> list[dict]:
    path = faq_path()
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    return list(raw.get("faqs") or [])


def list_source_ids() -> set[str]:
    return {str(item["id"]) for item in load_items()}


def poll() -> list[str]:
    state = source_state(SOURCE)
    if state["paused"]:
        return []
    emitted: list[str] = []
    for item in load_items():
        doc = from_faq(item)
        event = emit_upsert(doc, {"item": item})
        if event:
            emitted.append(doc.doc_id)
    touch_poll(SOURCE)
    return emitted
