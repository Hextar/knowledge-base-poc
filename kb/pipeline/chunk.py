"""Split a canonical document into section chunks with a context header."""

from __future__ import annotations

import re

from kb.models import CanonicalDocument, Chunk, make_chunk_id

HEADING = re.compile(r"^##\s+(.+)$", re.MULTILINE)


def _header(doc: CanonicalDocument, version: int, section: str) -> str:
    return (
        f"Title: {doc.title}\n"
        f"Source: {doc.source}\n"
        f"Scope: {doc.scope}\n"
        f"Region: {doc.region}\n"
        f"Country: {doc.country}\n"
        f"Version: {version}\n"
        f"Section: {section}\n"
    )


def split_sections(content: str) -> list[tuple[str, str]]:
    # Split on ## headings. Text before the first heading becomes the intro chunk.
    matches = list(HEADING.finditer(content))
    if not matches:
        text = content.strip()
        return [("body", text)] if text else []
    sections: list[tuple[str, str]] = []
    preamble = content[: matches[0].start()].strip()
    if preamble:
        sections.append(("intro", preamble))
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(content)
        body = content[start:end].strip()
        title = match.group(1).strip()
        text = f"{title}\n{body}".strip()
        if text:
            sections.append((title, text))
    return sections


def chunk_document(doc: CanonicalDocument, version: int, updated_at: str) -> list[Chunk]:
    chunks: list[Chunk] = []
    for position, (section, body) in enumerate(split_sections(doc.content)):
        header = _header(doc, version, section)
        # text includes the metadata header for search; body is the display passage.
        chunks.append(
            Chunk(
                chunk_id=make_chunk_id(doc.doc_id, version, position),
                doc_id=doc.doc_id,
                source=doc.source,
                version=version,
                position=position,
                title=doc.title,
                section=section,
                text=f"{header}\n{body}",
                body=body,
                scope=doc.scope,
                region=doc.region,
                country=doc.country,
                groups=list(doc.groups),
                valid_from=doc.valid_from,
                valid_to=doc.valid_to,
                effective_date=doc.effective_date,
                supersedes=doc.supersedes,
                authority=doc.authority,
                language=doc.language,
                updated_at=updated_at,
                is_current=False,
            )
        )
    return chunks
