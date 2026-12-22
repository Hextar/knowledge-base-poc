"""Compare source IDs with the index and tombstone documents that disappeared."""

from __future__ import annotations

from kb.config import MASS_DELETE_RATIO
from kb.connectors import faq, policies
from kb.models import make_doc_id
from kb.store import (
    has_pending_event,
    list_connector_ids,
    list_documents,
    publish_event,
    set_source_paused,
    source_state,
    touch_reconcile,
)

SOURCES = {
    "policies": policies,
    "faq": faq,
}


def indexed_ids(source: str) -> set[str]:
    # Include live documents even if the connector index row is missing.
    ids = set(list_connector_ids(source))
    for doc in list_documents(include_deleted=False):
        if doc["source"] == source:
            ids.add(doc["source_id"])
    return ids


def reconcile_source(source: str, confirm_mass_delete: bool = False) -> dict:
    """Tombstone indexed documents that disappeared from the source.

    If more than half of the indexed IDs vanished, pause the source until the
    console confirms the mass delete.
    """
    module = SOURCES[source]
    present = module.list_source_ids()
    indexed = indexed_ids(source)
    missing = sorted(indexed - present)
    state = source_state(source)

    if state["paused"] and not confirm_mass_delete:
        touch_reconcile(source)
        return {
            "source": source,
            "paused": True,
            "missing": missing,
            "tombstones": [],
            "reason": state["pause_reason"],
        }

    if indexed and missing and (len(missing) / len(indexed)) > MASS_DELETE_RATIO:
        if not confirm_mass_delete:
            reason = (
                f"più della metà dei documenti è sparita "
                f"({len(missing)}/{len(indexed)}); fonte in pausa"
            )
            set_source_paused(source, True, reason)
            touch_reconcile(source)
            return {
                "source": source,
                "paused": True,
                "missing": missing,
                "tombstones": [],
                "reason": reason,
            }

    tombstones: list[str] = []
    for source_id in missing:
        doc_id = make_doc_id(source, source_id)
        if has_pending_event(doc_id):
            # A delete (or other event) is already queued; do not enqueue a second one.
            tombstones.append(doc_id)
            continue
        publish_event(doc_id, source, "delete", {"source_id": source_id, "via": "reconciler"})
        tombstones.append(doc_id)

    if confirm_mass_delete:
        set_source_paused(source, False, "")
    touch_reconcile(source)
    return {
        "source": source,
        "paused": False,
        "missing": missing,
        "tombstones": tombstones,
        "reason": "",
    }


def reconcile_all(confirm_mass_delete: bool = False) -> list[dict]:
    return [reconcile_source(source, confirm_mass_delete) for source in SOURCES]
