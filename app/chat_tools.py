"""Summaries of MCP tool traces shown inside each chat answer."""

from __future__ import annotations

import html
from typing import Any

TOOL_COPY: dict[str, tuple[str, str]] = {
    "search_knowledge": (
        "Ricerca nella knowledge base",
        "Cerca i documenti HR pertinenti alla domanda. Ogni risultato passa dai controlli di permesso, regione e validità.",
    ),
    "get_document": (
        "Apertura del documento",
        "Apre il testo completo di un documento, se l'utente della sessione può vederlo.",
    ),
    "get_document_history": (
        "Storico delle versioni",
        "Mostra le versioni di un documento, con data e motivo della sostituzione.",
    ),
    "describe_capabilities": (
        "Elenco di fonti e strumenti",
        "Elenca le fonti e gli strumenti disponibili per l'utente della sessione.",
    ),
    "query_records": (
        "Lettura del contratto",
        "Legge in tempo reale stipendio, ferie residue e dati contrattuali visibili all'utente della sessione.",
    ),
}

REASON_COPY: dict[str, tuple[str, str]] = {
    "region": (
        "Fuori regione",
        "Il documento vale per un altro paese o un'altra regione rispetto all'utente della sessione.",
    ),
    "permissions": (
        "Permessi insufficienti",
        "L'utente non appartiene a un gruppo autorizzato a vedere questo documento.",
    ),
    "validity": (
        "Fuori validità",
        "Il documento non è in vigore alla data odierna.",
    ),
    "stale_version": (
        "Versione non corrente",
        "Il passaggio appartiene a una versione precedente del documento e non viene restituito.",
    ),
    "superseded": (
        "Documento sostituito",
        "Un documento più recente ha sostituito questo testo.",
    ),
    "deleted": (
        "Documento eliminato",
        "Il documento è stato rimosso dalla fonte.",
    ),
    "missing": (
        "Documento non trovato",
        "Il documento richiesto non esiste nella knowledge base.",
    ),
    "unknown": (
        "Motivo non specificato",
        "Il documento è stato escluso, ma il motivo non è stato registrato.",
    ),
}

RETURNED_HELP = (
    "Documenti visibili a questo utente. L'assistente può usarli nella risposta."
)
EXCLUDED_HELP = (
    "Documenti trovati ma scartati da un controllo di accesso, regione o validità. "
    "Non entrano nella risposta."
)


def summarize_tool_call(entry: dict[str, Any]) -> dict[str, Any]:
    payload = entry.get("payload") or {}
    discarded = list(payload.get("discarded") or [])
    reasons: dict[str, int] = {}
    for item in discarded:
        reason = str(item.get("reason") or "unknown")
        reasons[reason] = reasons.get(reason, 0) + 1
    return {
        "tool": str(entry.get("tool") or "unknown"),
        "returned": _returned_count(payload),
        "discarded": len(discarded),
        "reasons": reasons,
    }


def outline_tool_call(entry: dict[str, Any]) -> dict[str, Any]:
    summary = summarize_tool_call(entry)
    tool = summary["tool"]
    title, help_text = TOOL_COPY.get(
        tool,
        (tool.replace("_", " "), "Strumento usato per costruire questa risposta."),
    )
    returned = int(summary["returned"])
    discarded = int(summary["discarded"])
    children = [
        {
            "label": f"{label} ({count})",
            "help": reason_help,
        }
        for reason, count in summary["reasons"].items()
        for label, reason_help in [_reason_copy(reason)]
    ]
    excluded_label = (
        "Nessun documento escluso"
        if discarded == 0
        else _count_label(discarded, "documento escluso", "documenti esclusi")
    )
    return {
        "tool": tool,
        "title": title,
        "help": help_text,
        "items": [
            {
                "label": _count_label(returned, "documento restituito", "documenti restituiti"),
                "help": RETURNED_HELP,
                "children": [],
            },
            {
                "label": excluded_label,
                "help": EXCLUDED_HELP,
                "children": children,
            },
        ],
    }


def render_tool_outline(outline: dict[str, Any]) -> str:
    items_html = "".join(_render_item(item) for item in outline.get("items") or [])
    return (
        "<div class='trace-outline'>"
        "<div class='trace-title'>"
        f"<span>{html.escape(str(outline.get('title') or ''))}</span>"
        f"{_info_icon(str(outline.get('help') or ''))}"
        "</div>"
        f"<ul>{items_html}</ul>"
        "</div>"
    )


def _render_item(item: dict[str, Any]) -> str:
    children = item.get("children") or []
    nested = ""
    if children:
        nested = "<ul>" + "".join(_render_item(child) for child in children) + "</ul>"
    return (
        "<li>"
        "<div class='trace-row'>"
        f"<span>{html.escape(str(item.get('label') or ''))}</span>"
        f"{_info_icon(str(item.get('help') or ''))}"
        "</div>"
        f"{nested}"
        "</li>"
    )


def _info_icon(help_text: str) -> str:
    escaped = html.escape(help_text, quote=True)
    visible = html.escape(help_text)
    return (
        f"<span class='trace-info' tabindex='0' title='{escaped}' "
        f"aria-label='{escaped}'>i"
        f"<span class='trace-tip' role='tooltip'>{visible}</span>"
        "</span>"
    )


def _reason_copy(reason: str) -> tuple[str, str]:
    return REASON_COPY.get(
        reason,
        (reason.replace("_", " "), "Il documento è stato escluso da un controllo della knowledge base."),
    )


def _count_label(count: int, singular: str, plural: str) -> str:
    noun = singular if count == 1 else plural
    return f"{count} {noun}"


def _returned_count(payload: dict[str, Any]) -> int:
    if "results" in payload:
        return len(payload.get("results") or [])
    if "document" in payload:
        return 1 if payload.get("document") else 0
    if "history" in payload:
        return len(payload.get("history") or [])
    if "sources" in payload:
        return len(payload.get("sources") or [])
    if "records" in payload:
        return len(payload.get("records") or [])
    return 0
