"""Format cited answers, quoted passages, and source cards."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

MONTHS_IT = (
    "gennaio",
    "febbraio",
    "marzo",
    "aprile",
    "maggio",
    "giugno",
    "luglio",
    "agosto",
    "settembre",
    "ottobre",
    "novembre",
    "dicembre",
)
SENTENCE = re.compile(r"(.+?[.!?])(?:\s|$)")
ATTRIBUTION = re.compile(
    r"^(?P<prefix>>\s*)?(?:—|-)\s*\*?[^*\n]+?\*?\s*·\s*versione\s+\S+\s*\[(?P<n>\d+)\]\s*$"
)
CITATION_LINE = re.compile(r"^(?:>\s*)?\[(\d+)\]\s*$")
CITATION_MARK = re.compile(r"\[(\d+)\]")
FOOTNOTE_MARK = re.compile(r"\[\^(\d+)\]")
FOOTNOTE_DEF = re.compile(r"^\s*\[(?:\^)?\d+\]:\s+\S")
SUPERSCRIPT_MARK = re.compile(r"\[([¹²³⁴⁵⁶⁷⁸⁹])\]")
SUPERSCRIPT_BARE = re.compile(r"(?<!\w)([¹²³⁴⁵⁶⁷⁸⁹])(?!\w)")
SUPERSCRIPT_DIGIT = str.maketrans("¹²³⁴⁵⁶⁷⁸⁹", "123456789")
FONTI_HEADER = re.compile(
    r"^\s*(?:\*\*)?fonti(?:\s+utilizzate)?\s*:?\s*(?:\*\*)?\s*$",
    re.IGNORECASE,
)


def quote_passage(text: str, title: str = "", section: str = "") -> str:
    # Drop a repeated title or section heading so the quote starts at the body.
    lines = [line.rstrip() for line in (text or "").strip().splitlines()]
    while lines and not lines[0].strip():
        lines.pop(0)
    heading = _normalize_heading(lines[0]) if lines else ""
    skip = {_normalize_heading(title), _normalize_heading(section)} - {""}
    if heading and heading in skip:
        lines = lines[1:]
        while lines and not lines[0].strip():
            lines.pop(0)
    return "\n".join(lines).strip() or (text or "").strip()


def format_cited_answer(text: str, citation: dict[str, Any], index: int = 1) -> str:
    passage = quote_passage(
        text,
        title=str(citation.get("title") or ""),
        section=str(citation.get("section") or ""),
    )
    lead = _lead_sentence(passage)
    quote = "\n".join(f"> {line}" if line.strip() else ">" for line in passage.splitlines())
    return f"{lead}\n\n{quote}\n>\n> [{index}]"


def normalize_citation_marks(answer: str) -> str:
    # Treat Markdown footnotes and superscript markers as the same numbered citations.
    text = FOOTNOTE_MARK.sub(r"[\1]", answer or "")
    text = SUPERSCRIPT_MARK.sub(
        lambda match: f"[{match.group(1).translate(SUPERSCRIPT_DIGIT)}]",
        text,
    )
    text = SUPERSCRIPT_BARE.sub(
        lambda match: f"[{match.group(1).translate(SUPERSCRIPT_DIGIT)}]",
        text,
    )
    lines = [line for line in text.splitlines() if not FOOTNOTE_DEF.match(line)]
    return "\n".join(lines)


def compact_source_attribution(answer: str) -> str:
    # Turn "— Title · versione N [1]" lines into a bare [1] marker.
    lines = []
    for line in normalize_citation_marks(answer).splitlines():
        match = ATTRIBUTION.match(line.strip())
        if match:
            prefix = match.group("prefix") or ""
            lines.append(f"{prefix}[{match.group('n')}]")
            continue
        lines.append(line)
    return "\n".join(lines)


def strip_source_list(answer: str) -> str:
    # The chat already shows numbered citations, so drop a trailing Fonti block.
    lines = compact_source_attribution(answer).splitlines()
    cut = None
    for index, line in enumerate(lines):
        if FONTI_HEADER.match(line.strip()):
            cut = index
            break
    if cut is None:
        return "\n".join(lines)
    while cut > 0 and lines[cut - 1].strip() in ("", "---"):
        cut -= 1
    return "\n".join(lines[:cut]).rstrip()


def strip_echoed_question(answer: str, question: str) -> str:
    stripped = (answer or "").lstrip()
    asked = (question or "").strip()
    if asked and stripped.lower().startswith(asked.lower()):
        rest = stripped[len(asked) :].lstrip(" \t\n?:.-")
        return rest or answer
    return answer


def cited_sources(answer: str, sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    selected: list[dict[str, Any]] = []
    for index, source in enumerate(sources, start=1):
        marker = f"[{source.get('n') or index}]"
        if marker in (answer or ""):
            item = dict(source)
            item["n"] = int(source.get("n") or index)
            selected.append(item)
    return selected or list(sources)


def format_updated_at(value: str) -> str:
    raw = (value or "").strip()
    if not raw:
        return ""
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return raw
    month = MONTHS_IT[parsed.month - 1]
    return f"{parsed.day} {month} {parsed.year}, {parsed.strftime('%H:%M')}"


def citation_help(source: dict[str, Any]) -> str:
    title = str(source.get("title") or "Documento")
    version = source.get("version") or ""
    updated = format_updated_at(str(source.get("updated_at") or ""))
    meta = f"versione {version}"
    if updated:
        meta = f"{meta} · {updated}"
    return f"{title} · {meta}"


def split_cited_display(answer: str) -> tuple[str, str, list[int]]:
    lead: list[str] = []
    quote: list[str] = []
    numbers: list[int] = []
    for line in strip_source_list(answer).splitlines():
        stripped = line.strip()
        if FONTI_HEADER.match(stripped):
            break
        citation = CITATION_LINE.match(stripped)
        if citation:
            number = int(citation.group(1))
            if number not in numbers:
                numbers.append(number)
            continue
        for match in CITATION_MARK.finditer(stripped):
            number = int(match.group(1))
            if number not in numbers:
                numbers.append(number)
        if stripped.startswith(">"):
            quote.append(re.sub(r"^>\s?", "", stripped))
            continue
        if quote:
            quote.append(stripped)
        else:
            lead.append(line)
    while quote and not quote[-1].strip():
        quote.pop()
    return "\n".join(lead).strip(), "\n".join(quote).strip(), numbers


def _lead_sentence(passage: str) -> str:
    text = " ".join(passage.split())
    match = SENTENCE.match(text)
    if match:
        return match.group(1).strip()
    return text


def _normalize_heading(value: str) -> str:
    return re.sub(r"^#+\s*", "", (value or "").strip()).rstrip("?").lower()
