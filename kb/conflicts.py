"""Conflict rule: scope, validity, explicit supersession, authority, effective date."""

from __future__ import annotations

import re
from typing import Any

TOKEN = re.compile(r"[a-zàèéìòù0-9]{4,}", re.IGNORECASE)


def _tokens(text: str) -> set[str]:
    return {match.group(0).lower() for match in TOKEN.finditer(text or "")}


def _same_question(left: dict[str, Any], right: dict[str, Any]) -> bool:
    # Explicit replacement counts as the same question even if the titles differ.
    if left.get("supersedes") == right["doc_id"] or right.get("supersedes") == left["doc_id"]:
        return True
    left_tokens = _tokens(str(left.get("title") or ""))
    right_tokens = _tokens(str(right.get("title") or ""))
    if not left_tokens or not right_tokens:
        return False
    overlap = len(left_tokens & right_tokens) / max(len(left_tokens), len(right_tokens))
    return overlap >= 0.5


def _compatible_country(left: dict[str, Any], right: dict[str, Any]) -> bool:
    left_country = left.get("country") or "ALL"
    right_country = right.get("country") or "ALL"
    return left_country in ("ALL", right_country) or right_country in ("ALL", left_country)


def _is_valid(record: dict[str, Any], today: str) -> bool:
    valid_from = record.get("valid_from") or ""
    valid_to = record.get("valid_to") or ""
    if valid_from and valid_from > today:
        return False
    if valid_to and valid_to < today:
        return False
    return True


def _better(left: dict[str, Any], right: dict[str, Any], today: str) -> tuple[dict[str, Any], str] | None:
    """Return the winner and reason if the two records conflict, else None."""
    if left["doc_id"] == right["doc_id"]:
        return None
    if left.get("scope") != right.get("scope"):
        return None
    if not _compatible_country(left, right):
        return None
    if not _same_question(left, right):
        return None

    # Tie-break in order: country-specific scope, validity, explicit replacement,
    # authority, then the later effective date.
    left_scope = 1 if left.get("country") not in ("", "ALL") else 0
    right_scope = 1 if right.get("country") not in ("", "ALL") else 0
    if left_scope != right_scope:
        winner = left if left_scope > right_scope else right
        return winner, "ambito"

    left_valid = _is_valid(left, today)
    right_valid = _is_valid(right, today)
    if left_valid != right_valid:
        winner = left if left_valid else right
        return winner, "validità alla data"

    if left.get("supersedes") == right["doc_id"]:
        return left, "sostituzione esplicita"
    if right.get("supersedes") == left["doc_id"]:
        return right, "sostituzione esplicita"

    left_auth = int(left.get("authority") or 0)
    right_auth = int(right.get("authority") or 0)
    if left_auth != right_auth:
        winner = left if left_auth > right_auth else right
        return winner, "autorevolezza"

    left_date = left.get("effective_date") or ""
    right_date = right.get("effective_date") or ""
    if left_date != right_date:
        winner = left if left_date > right_date else right
        return winner, "data di efficacia"
    return None


def apply_conflicts(rows: list[dict[str, Any]], today: str) -> list[dict[str, Any]]:
    """Drop every chunk of a losing document and annotate the winner.

    Sections of the same document are not in conflict with each other.
    """
    remaining = list(rows)
    notes: dict[str, list[str]] = {row["chunk_id"]: [] for row in remaining}
    dropped_docs: set[str] = set()

    # Compare each pair once. A losing document drops all of its chunks.
    for i, left in enumerate(remaining):
        if left["doc_id"] in dropped_docs:
            continue
        for right in remaining[i + 1 :]:
            if left["doc_id"] in dropped_docs or right["doc_id"] in dropped_docs:
                continue
            decision = _better(left, right, today)
            if decision is None:
                continue
            winner, reason = decision
            loser = right if winner is left else left
            dropped_docs.add(loser["doc_id"])
            notes[winner["chunk_id"]].append(
                f"preferito a {loser['title']} ({loser['doc_id']}) per {reason}"
            )

    out: list[dict[str, Any]] = []
    for row in remaining:
        if row["doc_id"] in dropped_docs:
            continue
        annotated = dict(row)
        annotated["conflict_notes"] = notes.get(row["chunk_id"], [])
        out.append(annotated)
    return out
