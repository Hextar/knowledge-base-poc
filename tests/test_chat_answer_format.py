"""Requirement 5.4 / 5.5: answers quote sources with readable citations."""

from __future__ import annotations

from app.chat_format import quote_passage

def test_quote_passage_drops_the_faq_question_heading() -> None:
    passage = quote_passage(
        "Quanti giorni di smart working posso fare in Italia?\n"
        "In Italia la policy in vigore consente fino a 3 giorni di smart working a settimana.",
        title="Quanti giorni di smart working posso fare in Italia?",
        section="Quanti giorni di smart working posso fare in Italia?",
    )
    assert passage.startswith("In Italia la policy")
    assert "3 giorni" in passage
    assert not passage.startswith("Quanti giorni")
