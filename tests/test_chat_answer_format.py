"""Requirement 5.4 / 5.5: answers quote sources with readable citations."""

from __future__ import annotations

from pathlib import Path

from agent.hr_assistant import ask
from agent.format import (
    citation_help,
    compact_source_attribution,
    format_cited_answer,
    format_updated_at,
    quote_passage,
    split_cited_display,
)

ROOT = Path(__file__).resolve().parent.parent
CHAT = ROOT / "app" / "chat" / "app.py"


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


def test_citation_help_keeps_title_version_and_time() -> None:
    help_text = citation_help(
        {
            "title": "Policy smart working Italia",
            "version": 1,
            "updated_at": "2026-12-21T11:59:20+00:00",
        }
    )
    assert "Policy smart working Italia" in help_text
    assert "versione 1" in help_text
    assert "21 dicembre 2026, 11:59" in help_text
    assert "2026-12-21T11:59:20+00:00" not in help_text


def test_split_cited_display_leaves_a_clickable_marker() -> None:
    lead, quote, numbers = split_cited_display(
        "Sì, puoi lavorare dall'estero per un massimo di 10 giorni.\n\n"
        "> Sì, puoi lavorare dall'estero per un massimo di 10 giorni. Oltre i 10 giorni serve un accordo scritto.\n"
        ">\n"
        "> [1]"
    )
    assert lead.startswith("Sì, puoi lavorare")
    assert "accordo scritto" in quote
    assert "[1]" not in quote
    assert numbers == [1]


def test_split_cited_display_drops_a_duplicate_fonti_list() -> None:
    lead, quote, numbers = split_cited_display(
        "Puoi fare 3 giorni di smart working a settimana. [1]\n\n"
        "> I dipendenti possono lavorare in smart working fino a 3 giorni a settimana.\n"
        ">\n"
        "> [1]\n\n"
        "**Fonti**\n"
        "1. Policy smart working Italia, v3, 2026-12-21\n"
        "2. Policy smart working Italia, v3, 2026-12-21"
    )
    assert lead.startswith("Puoi fare 3 giorni")
    assert "Fonti" not in quote
    assert "Policy smart working Italia" not in quote
    assert numbers == [1]


def test_quoted_extract_does_not_repeat_the_source_title() -> None:
    answer = format_cited_answer(
        "I dipendenti in Italia possono lavorare in smart working fino a 3 giorni a settimana.",
        {"title": "Policy smart working Italia", "version": 1},
        1,
    )
    assert "[1]" in answer
    assert "Policy smart working Italia" not in answer
    compacted = compact_source_attribution(
        "> I dipendenti possono lavorare in smart working.\n"
        ">\n"
        "> — *Policy smart working Italia* · versione 1 [1]"
    )
    assert "[1]" in compacted
    assert "Policy smart working Italia" not in compacted
    assert "versione 1" not in compacted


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
    assert "[1]" in answer
    top = result["sources"][0]
    assert top["title"]
    assert top["version"] >= 1
    displayed = compact_source_attribution(answer)
    assert top["title"] not in displayed


def test_chat_renders_markdown_answers_and_clickable_sources() -> None:
    source = CHAT.read_text(encoding="utf-8")
    assert "split_cited_display" in source
    assert "st.button" in source
    assert 'f"[{number}]"' in source or "f'[{number}]'" in source
    assert "st.dialog" in source
    assert "Fonti" not in source
    assert "source_card_label" not in source
    assert "st.html(render_source_cards" not in source
    assert "st.write(\n                    f\"[{index}]" not in source
    cite_css = source.split('[class*="st-key-cite-"] button {', 1)[1].split("}", 1)[0]
    assert "border:" in cite_css
    assert "border: none" not in cite_css
    assert "background: transparent" not in cite_css
    assert "cursor: pointer" in cite_css


def test_citation_button_keeps_the_marker_visible_on_hover() -> None:
    source = CHAT.read_text(encoding="utf-8")
    assert '[class*="st-key-cite-"] button p' in source
    label_css = source.split('[class*="st-key-cite-"] button p', 1)[1].split("}", 1)[0]
    assert "color:" in label_css
    assert "inherit" in label_css or "#f6f1e8" in label_css
    hover_css = source.split('[class*="st-key-cite-"] button:hover', 1)[1]
    assert "#f6f1e8" in hover_css.split("[class*=", 1)[0]


def test_chat_messages_keep_even_horizontal_padding() -> None:
    source = CHAT.read_text(encoding="utf-8")
    block = source.split('[data-testid="stChatMessage"] {', 1)[1].split("}", 1)[0]
    assert "padding:" in block
    assert "padding: 16px 0" not in block
    assert "padding-right: 0" not in source
