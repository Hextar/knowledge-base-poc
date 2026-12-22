"""Citation numbers stay bound to the document the answer actually used."""

from __future__ import annotations

from agent.format import normalize_citation_marks, split_cited_display, strip_source_list
from agent.hr_assistant import _CitationIndex, _finalize_cited_answer


POLICY = {
    "doc_id": "policies:smart-working-italia",
    "title": "Policy smart working Italia",
    "version": 3,
    "section": "Giorni di smart working",
    "excerpt": (
        "I dipendenti in Italia possono lavorare in smart working fino a 3 giorni a settimana. "
        "I restanti giorni si svolgono in sede, salvo diverso accordo con il manager."
    ),
}
POLICY_REQUEST = {
    "doc_id": "policies:smart-working-italia",
    "title": "Policy smart working Italia",
    "version": 3,
    "section": "Richiesta",
    "excerpt": (
        "La richiesta si invia sul portale HR almeno 5 giorni lavorativi prima. "
        "Il manager approva o rifiuta entro 2 giorni."
    ),
}
FAQ = {
    "doc_id": "faq:faq-smart-working-it",
    "title": "Quanti giorni di smart working posso fare in Italia?",
    "version": 1,
    "section": "Quanti giorni di smart working posso fare in Italia?",
    "excerpt": "In Italia la policy in vigore consente fino a 3 giorni di smart working a settimana.",
}


def _index_with_duplicate_policy_chunks() -> _CitationIndex:
    index = _CitationIndex()
    index.add(POLICY)
    index.add(POLICY_REQUEST)
    index.add(FAQ)
    return index


def test_duplicate_policy_chunks_share_one_citation_number() -> None:
    index = _index_with_duplicate_policy_chunks()
    assert [hit["n"] for hit in index.hits] == [1, 1, 2]
    assert [source["doc_id"] for source in index.sources] == [
        "policies:smart-working-italia",
        "faq:faq-smart-working-it",
    ]
    assert [source["n"] for source in index.sources] == [1, 2]


def test_two_policy_sections_do_not_open_the_faq() -> None:
    index = _index_with_duplicate_policy_chunks()
    answer = (
        "Puoi fare fino a **3 giorni di smart working a settimana** [1].\n\n"
        "La richiesta va inviata sul portale HR almeno 5 giorni prima [2].\n\n"
        "> I dipendenti in Italia possono lavorare in smart working fino a 3 giorni a settimana. [1]\n"
        "> La richiesta si invia sul portale HR almeno 5 giorni lavorativi prima. "
        "Il manager approva o rifiuta entro 2 giorni. [2]\n\n"
        "**Fonti**\n"
        '1. *Policy smart working Italia*, v3, 2026-12-21 — sezione "Giorni di smart working"\n'
        '2. *Policy smart working Italia*, v3, 2026-12-21 — sezione "Richiesta"\n'
    )
    rewritten, sources = _finalize_cited_answer(answer, index.hits, index.sources)
    assert [source["doc_id"] for source in sources] == ["policies:smart-working-italia"]
    assert sources[0]["n"] == 1
    assert "[2]" not in rewritten
    assert "[1]" in rewritten
    assert "[1][1]" not in rewritten
    assert "Fonti" not in rewritten
    assert "faq:faq-smart-working-it" not in {source["doc_id"] for source in sources}


def test_expense_policy_and_faq_keep_distinct_citations() -> None:
    index = _CitationIndex()
    index.add(
        {
            "doc_id": "policies:rimborsi-spese",
            "title": "Policy rimborsi spese",
            "version": 1,
            "excerpt": (
                "Caricare lo scontrino sul portale entro 30 giorni. "
                "Senza scontrino il rimborso non viene pagato."
            ),
        }
    )
    index.add(
        {
            "doc_id": "faq:faq-rimborso",
            "title": "Come chiedo un rimborso spese?",
            "version": 1,
            "excerpt": (
                "Carica lo scontrino sul portale entro 30 giorni. "
                "I pasti in trasferta hanno un tetto di 35 euro o 50 dollari canadesi."
            ),
        }
    )
    index.add(
        {
            "doc_id": "policies:rimborsi-spese",
            "title": "Policy rimborsi spese",
            "version": 1,
            "excerpt": "I rimborsi approvati vengono pagati con lo stipendio del mese successivo.",
        }
    )
    answer = (
        "Carica lo scontrino sul portale entro 30 giorni [1][2].\n\n"
        '> "Caricare lo scontrino sul portale entro 30 giorni. '
        'Senza scontrino il rimborso non viene pagato." [1]\n'
        '> "Carica lo scontrino sul portale entro 30 giorni. '
        'I pasti in trasferta hanno un tetto di 35 euro o 50 dollari canadesi." [2]\n'
    )
    rewritten, sources = _finalize_cited_answer(answer, index.hits, index.sources)
    assert [source["doc_id"] for source in sources] == [
        "policies:rimborsi-spese",
        "faq:faq-rimborso",
    ]
    assert "[1]" in rewritten
    assert "[2]" in rewritten
    assert "[1][1]" not in rewritten


def test_policy_and_faq_keep_distinct_citations() -> None:
    index = _index_with_duplicate_policy_chunks()
    answer = (
        "Puoi fare fino a 3 giorni di smart working a settimana [1][2].\n\n"
        "> I dipendenti in Italia possono lavorare in smart working fino a 3 giorni a settimana. [1]\n"
        "> In Italia la policy in vigore consente fino a 3 giorni di smart working a settimana. [2]\n\n"
        "**Fonti**\n"
        "1. Policy smart working Italia, v3, 2026-12-21\n"
        "2. Quanti giorni di smart working posso fare in Italia?, v1, 2026-12-21\n"
    )
    rewritten, sources = _finalize_cited_answer(answer, index.hits, index.sources)
    assert [source["doc_id"] for source in sources] == [
        "policies:smart-working-italia",
        "faq:faq-smart-working-it",
    ]
    assert [source["n"] for source in sources] == [1, 2]
    assert "[1]" in rewritten
    assert "[2]" in rewritten
    assert "Fonti" not in rewritten


def test_quoted_policy_sections_map_to_the_policy_without_a_fonti_list() -> None:
    index = _index_with_duplicate_policy_chunks()
    answer = (
        "Puoi fare 3 giorni di smart working a settimana [1]. "
        "Il manager risponde entro 2 giorni [2].\n\n"
        "> I dipendenti in Italia possono lavorare in smart working fino a 3 giorni a settimana. "
        "I restanti giorni si svolgono in sede, salvo diverso accordo con il manager. [1]\n"
        "> La richiesta si invia sul portale HR almeno 5 giorni lavorativi prima. "
        "Il manager approva o rifiuta entro 2 giorni. [2]\n"
    )
    rewritten, sources = _finalize_cited_answer(answer, index.hits, index.sources)
    assert [source["doc_id"] for source in sources] == ["policies:smart-working-italia"]
    assert "[2]" not in rewritten
    assert rewritten.count("[1]") >= 1


def test_policy_quote_is_labeled_one_when_both_quotes_were_marked_two() -> None:
    index = _CitationIndex()
    index.add(
        {
            "doc_id": "policies:smart-working-italia",
            "title": "Policy smart working Italia",
            "version": 4,
            "section": "Giorni di smart working",
            "excerpt": (
                "I dipendenti in Italia possono lavorare in smart working fino a 2 giorni a settimana. "
                "I restanti giorni si svolgono in sede, salvo diverso accordo con il manager."
            ),
        }
    )
    index.add(
        {
            "doc_id": "policies:smart-working-italia",
            "title": "Policy smart working Italia",
            "version": 4,
            "section": "Richiesta",
            "excerpt": (
                "La richiesta si invia sul portale HR almeno 5 giorni lavorativi prima. "
                "Il manager approva o rifiuta entro 2 giorni."
            ),
        }
    )
    index.add(
        {
            "doc_id": "employees:giulia",
            "title": "Contratto di Giulia",
            "version": 1,
            "excerpt": (
                "Contratto di Giulia\n## Dati contrattuali\n"
                "Ruolo: dipendente Paese: IT Regione: EU Tipo di contratto: indeterminato"
            ),
        }
    )
    answer = (
        "La policy ufficiale vigente stabilisce che puoi fare fino a 2 giorni di smart working a settimana. [1]\n\n"
        "Per fare richiesta: almeno 5 giorni lavorativi prima tramite il portale HR; "
        "il manager risponde entro 2 giorni. [2]\n\n"
        "> I dipendenti in Italia possono lavorare in smart working fino a 2 giorni a settimana. "
        "I restanti giorni si svolgono in sede, salvo diverso accordo con il manager. "
        "La richiesta si invia sul portale HR almeno 5 giorni lavorativi prima. "
        "Il manager approva o rifiuta entro 2 giorni. [2]\n"
        "> [2]\n\n"
        "> ## Dati contrattuali\n"
        "> Ruolo: dipendente Paese: IT Regione: EU Tipo di contratto: indeterminato [2]\n"
    )
    rewritten, sources = _finalize_cited_answer(answer, index.hits, index.sources)
    quote_lines = [line for line in rewritten.splitlines() if line.strip().startswith(">")]
    assert [source["doc_id"] for source in sources] == ["policies:smart-working-italia"]
    assert any("[1]" in line for line in quote_lines)
    assert all("[2]" not in line for line in quote_lines)
    assert "Dati contrattuali" not in rewritten
    assert "[2]" not in rewritten


def test_superscript_citations_become_numbered_markers() -> None:
    assert "[1]" in normalize_citation_marks("Puoi fare 2 giorni. ¹")
    assert "[2]" in normalize_citation_marks("Serve un accordo. [²]")
    assert "¹" not in normalize_citation_marks("Puoi fare 2 giorni. ¹")


def test_markdown_footnotes_become_numbered_citations() -> None:
    index = _index_with_duplicate_policy_chunks()
    answer = (
        "Puoi fare 3 giorni di smart working a settimana. [^1]\n\n"
        "> I dipendenti in Italia possono lavorare in smart working fino a 3 giorni a settimana.\n\n"
        "[^1]: Policy smart working Italia, v3\n"
    )
    rewritten, sources = _finalize_cited_answer(answer, index.hits, index.sources)
    assert [source["doc_id"] for source in sources] == ["policies:smart-working-italia"]
    assert "[1]" in rewritten
    assert "[^1]" not in rewritten
    assert "Policy smart working Italia, v3" not in rewritten
    assert normalize_citation_marks(answer).count("[1]") >= 1


def test_strip_source_list_removes_the_duplicate_fonti_block() -> None:
    answer = (
        "Puoi fare 3 giorni. [1]\n\n"
        "> Testo della policy. [1]\n\n"
        "---\n\n"
        "**Fonti**\n"
        "1. Policy smart working Italia, v3, 2026-12-21\n"
        "2. Policy smart working Italia, v3, 2026-12-21\n"
    )
    cleaned = strip_source_list(answer)
    assert "Fonti" not in cleaned
    assert "Policy smart working Italia" not in cleaned
    lead, quote, numbers = split_cited_display(answer)
    assert "Fonti" not in lead
    assert "Fonti" not in quote
    assert "Policy smart working Italia" not in quote
    assert numbers == [1]
