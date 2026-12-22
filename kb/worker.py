"""Polling loop, event processing, and reconciler. Replaces Temporal in the POC."""

from __future__ import annotations

import time

from kb.config import (
    POLL_SECONDS,
    RECONCILE_SECONDS,
    confirm_deletes_path,
    reconcile_request_path,
    restore_request_path,
)
from kb.connectors import faq, policies
from kb.connectors.reconciler import reconcile_all
from kb.pipeline.publish import process_event
from kb.store import init_db, mark_event_processed, pending_events, set_source_paused


def poll_sources() -> None:
    policies.poll()
    faq.poll()


def process_pending(max_retries: int = 3) -> int:
    """Publish queued events. A repeated failure stays pending with last_error."""
    processed = 0
    for event in pending_events():
        last_error = None
        for _ in range(max_retries):
            try:
                process_event(event)
                last_error = None
                break
            except Exception as exc:  # retry, then leave the event pending
                last_error = str(exc)
        if last_error is None:
            mark_event_processed(event["id"])
            processed += 1
        else:
            # Passing error keeps processed_at empty so the next cycle retries.
            mark_event_processed(event["id"], error=last_error)
    return processed


def ingest_once(reconcile: bool = False, confirm_mass_delete: bool = False) -> None:
    init_db()
    poll_sources()
    process_pending()
    if reconcile:
        reconcile_all(confirm_mass_delete=confirm_mass_delete)
        process_pending()


def run_cycle(last_reconcile: float) -> float:
    """Poll, process events, and reconcile when due or when the console asked."""
    confirm_path = confirm_deletes_path()
    request_path = reconcile_request_path()
    restore_path = restore_request_path()
    # The console writes these files; the worker is the only process that reads them.
    confirm = confirm_path.exists()
    requested = request_path.exists()
    restored = restore_path.exists()
    if restored:
        # A mass-delete pause skips polling, so restore has to resume the sources first.
        set_source_paused("policies", False, "")
        set_source_paused("faq", False, "")
    poll_sources()
    process_pending()
    now = time.time()
    if requested or confirm or restored or (now - last_reconcile) >= RECONCILE_SECONDS:
        reconcile_all(confirm_mass_delete=confirm)
        process_pending()
        last_reconcile = now
    if confirm:
        confirm_path.unlink(missing_ok=True)
    if requested:
        request_path.unlink(missing_ok=True)
    if restored:
        restore_path.unlink(missing_ok=True)
    return last_reconcile


def run_forever() -> None:
    init_db()
    last_reconcile = 0.0
    while True:
        try:
            last_reconcile = run_cycle(last_reconcile)
        except Exception as exc:
            print(f"worker cycle failed: {exc}", flush=True)
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    run_forever()
