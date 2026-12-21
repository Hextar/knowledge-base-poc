"""Poll the Markdown policy folder. Deletions are left to the reconciler."""

from __future__ import annotations

from kb.config import policies_dir
from kb.connectors.base import emit_upsert
from kb.pipeline.normalize import from_policy
from kb.store import source_state, touch_poll

SOURCE = "policies"


def list_source_ids() -> set[str]:
    folder = policies_dir()
    if not folder.exists():
        return set()
    ids: set[str] = set()
    for path in sorted(folder.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        doc = from_policy(str(path), raw)
        ids.add(doc.source_id)
    return ids


def poll() -> list[str]:
    state = source_state(SOURCE)
    if state["paused"]:
        return []
    folder = policies_dir()
    folder.mkdir(parents=True, exist_ok=True)
    emitted: list[str] = []
    for path in sorted(folder.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        doc = from_policy(str(path), raw)
        event = emit_upsert(doc, {"path": str(path), "raw": raw})
        if event:
            emitted.append(doc.doc_id)
    touch_poll(SOURCE)
    return emitted
