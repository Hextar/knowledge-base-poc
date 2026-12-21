"""Requirement 5.2.2: conflict rule and preference notes."""

from __future__ import annotations

from kb.conflicts import apply_conflicts


def _row(**overrides):
    base = {
        "chunk_id": "a#1#0",
        "doc_id": "policies:a",
        "title": "Policy smart working Italia",
        "scope": "smart_working",
        "country": "IT",
        "region": "EU",
        "authority": 10,
        "effective_date": "2025-01-01",
        "supersedes": "",
        "valid_from": "2025-01-01",
        "valid_to": "",
    }
    base.update(overrides)
    return base


def test_explicit_supersession_prefers_the_new_policy() -> None:
    old = _row(
        chunk_id="old#1#0",
        doc_id="policies:smart-working-italia-2023",
        title="Policy smart working Italia 2023",
        valid_to="2024-12-31",
        effective_date="2023-01-01",
    )
    new = _row(
        chunk_id="new#1#0",
        doc_id="policies:smart-working-italia",
        supersedes="policies:smart-working-italia-2023",
    )
    ranked = apply_conflicts([old, new], today="2026-12-21")
    ids = [row["doc_id"] for row in ranked]
    assert ids == ["policies:smart-working-italia"]
    assert ranked[0]["conflict_notes"]
    assert "sostituzione esplicita" in ranked[0]["conflict_notes"][0] or "validità alla data" in ranked[0]["conflict_notes"][0]


def test_conduct_faq_is_not_dropped_in_favor_of_the_policy() -> None:
    policy = _row(
        chunk_id="policy#1#0",
        doc_id="policies:codice-di-condotta",
        title="Codice di condotta",
        scope="conduct",
        country="IT",
        authority=10,
    )
    faq = _row(
        chunk_id="faq#1#0",
        doc_id="faq:faq-condotta",
        title="Dove segnalo una violazione del codice di condotta?",
        scope="conduct",
        country="ALL",
        authority=5,
    )
    ranked = apply_conflicts([policy, faq], today="2026-12-21")
    assert {row["doc_id"] for row in ranked} == {
        "policies:codice-di-condotta",
        "faq:faq-condotta",
    }


def test_sections_of_the_same_document_all_stay() -> None:
    intro = _row(chunk_id="policy#1#0")
    bands = _row(chunk_id="policy#1#1")
    ranked = apply_conflicts([intro, bands], today="2026-12-21")
    assert [row["chunk_id"] for row in ranked] == ["policy#1#0", "policy#1#1"]


def test_every_chunk_of_a_superseded_document_is_dropped() -> None:
    old_intro = _row(
        chunk_id="old#1#0",
        doc_id="policies:smart-working-italia-2023",
        title="Policy smart working Italia 2023",
        valid_to="2024-12-31",
        effective_date="2023-01-01",
    )
    old_body = _row(
        chunk_id="old#1#1",
        doc_id="policies:smart-working-italia-2023",
        title="Policy smart working Italia 2023",
        valid_to="2024-12-31",
        effective_date="2023-01-01",
    )
    new = _row(
        chunk_id="new#1#0",
        doc_id="policies:smart-working-italia",
        supersedes="policies:smart-working-italia-2023",
    )
    ranked = apply_conflicts([old_intro, old_body, new], today="2026-12-21")
    assert [row["doc_id"] for row in ranked] == ["policies:smart-working-italia"]


def test_unrelated_questions_do_not_conflict() -> None:
    policy = _row()
    faq = _row(
        chunk_id="faq#1#0",
        doc_id="faq:faq-lavoro-estero",
        title="Posso lavorare dall'estero?",
        country="ALL",
        authority=5,
    )
    ranked = apply_conflicts([policy, faq], today="2026-12-21")
    assert {row["doc_id"] for row in ranked} == {
        "policies:a",
        "faq:faq-lavoro-estero",
    }
