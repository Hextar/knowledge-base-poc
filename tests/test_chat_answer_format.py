"""Requirement 5.4 / 5.5: answers quote sources with readable citations."""

from __future__ import annotations

from pathlib import Path

from agent.hr_assistant import ask
from app.chat_format import format_updated_at, quote_passage, render_source_cards

ROOT = Path(__file__).resolve().parent.parent
CHAT = ROOT / "app" / "chat.py"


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


def test_format_updated_at_is_readable() -> None:
    assert format_updated_at("2026-12-21T11:59:20+00:00") == "21 dicembre 2026, 11:59"
    assert format_updated_at("") == ""


def test_source_cards_show_title_version_and_time() -> None:
    html = render_source_cards(
        [
            {
                "title": "Policy smart working Italia",
                "version": 1,
                "updated_at": "2026-12-21T11:59:20+00:00",
            }
        ]
    )
    assert "Policy smart working Italia" in html
    assert "versione 1" in html
    assert "21 dicembre 2026, 11:59" in html
    assert "2026-12-21T11:59:20+00:00" not in html
    assert "[1]" in html


def test_assistant_answers_directly_and_quotes_the_source(
    kb_env: Path, monkeypatch
) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    question = "Quanti giorni di smart working posso fare in Italia?"
    result = ask("giulia", question)
    answer = result["answer"]
    assert result["sources"]
    assert "3 giorni" in answer
    assert not answer.lstrip().startswith(question)
    assert ">" in answer
    top = result["sources"][0]
    assert top["title"] in answer
    assert f"versione {top['version']}" in answer or f"v{top['version']}" in answer


def test_chat_renders_markdown_answers_and_source_cards() -> None:
    source = CHAT.read_text(encoding="utf-8")
    assert "st.markdown(message[\"content\"])" in source or "st.markdown(message['content'])" in source
    assert "render_source_cards" in source
    assert "blockquote" in source
    assert "st.write(\n                    f\"[{index}]" not in source


def test_chat_messages_keep_even_horizontal_padding() -> None:
    source = CHAT.read_text(encoding="utf-8")
    block = source.split('[data-testid="stChatMessage"] {', 1)[1].split("}", 1)[0]
    assert "padding:" in block
    assert "padding: 16px 0" not in block
    assert "padding-right: 0" not in source
