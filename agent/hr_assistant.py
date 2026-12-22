"""HR assistant: Claude calls MCP tools; identity is the subprocess session."""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
from typing import Any

from mcp import Client, StdioServerParameters

from kb.connectors.employees import employee_ids_in_text, resolve_employee_ref
from agent.format import (
    compact_source_attribution,
    format_cited_answer,
    normalize_citation_marks,
    quote_passage,
    strip_echoed_question,
    strip_source_list,
)

SYSTEM_PROMPT = """You are the HR assistant. Use only the MCP tools.
Answer in the language of the question.
Do not repeat the user's question: answer directly.
Use Markdown: bold for the key facts.
After the answer, quote the source passage in a Markdown block that starts with >.
Cite every statement with the citation n from the tool results. Chunks of the same document share that n.
Do not add a Fonti list: title, version, and time are shown by the chat.
If the tools find no source, say so: do not answer from memory.
If a tool returns text, the session user may read it: permissions have already been applied.
"Riservato al gruppo HR" describes the audience of the document, not a refusal for this session. Answer with the facts in the text, including figures.
If the chunks do not contain the requested fact, call get_document on the same doc_id.
If the document appears only in discarded for permissions, say that it exists but is not visible with the session permissions. Do not report its content.
Do not ask for or invent the user's identity.
Show only the sources you actually used.
For remaining leave, salary, and contract data, call query_records: it reads the live source.
How many vacation days a country grants, and the holidays, are in the policy: use search_knowledge.
If the question asks how many vacation days a person has, answer with the annual entitlement and the holidays from that country's policy.
Remaining days only if the question asks how many are left. query_records does not replace the policy. leave_available is only the personal remaining balance.
Without employee_id, query_records returns the session user's contract.
When the question names another employee, call query_records with that person's name or id.
If the question is about another person, do not answer from the session user's contract.
HR may pass employee_id for another employee. Do not invent the identity.
Use the structured record fields (salary_annual, salary_monthly, leave_available, etc.).
Answer the question with those data. Do not list fields that are not needed.
"""

PERSONAL_QUERY = re.compile(
    r"a disposizione|disponibil|residu|rimast|\bleft\b|remaining|"
    r"stipend|salary|retribuz|\bral\b|contratt|\bpto\b|mensil|monthly",
    re.IGNORECASE,
)


def _server_params(user_id: str) -> StdioServerParameters:
    # The MCP subprocess inherits this identity. The model never receives it as a tool argument.
    root = os.environ.get("APP_ROOT") or os.getcwd()
    env = {
        "KB_USER_ID": user_id,
        "DATA_DIR": os.environ.get("DATA_DIR", os.path.join(root, "data")),
        "PATH": os.environ.get("PATH", ""),
        "PYTHONPATH": root,
        "HOME": os.environ.get("HOME", ""),
    }
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "kb.mcp_server"],
        env={key: value for key, value in env.items() if value},
        cwd=root,
    )


def _tool_payload(result: Any) -> dict[str, Any]:
    # MCP may return structured content, a nested result, or JSON text.
    structured = getattr(result, "structured_content", None)
    if isinstance(structured, dict) and structured:
        if (
            "results" in structured
            or "document" in structured
            or "history" in structured
            or "tools" in structured
            or "records" in structured
        ):
            return structured
        if "result" in structured and isinstance(structured["result"], dict):
            return structured["result"]
    text = _tool_text(result)
    try:
        parsed = json.loads(text) if text else {}
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _tool_text(result: Any) -> str:
    structured = getattr(result, "structured_content", None)
    if isinstance(structured, dict) and structured:
        return json.dumps(structured, ensure_ascii=False)
    parts = []
    for block in result.content:
        text = getattr(block, "text", None)
        if text:
            parts.append(text)
    return "\n".join(parts)


def _citation_from_record(record: dict[str, Any]) -> dict[str, Any]:
    citation = dict(record.get("citation") or {})
    citation["excerpt"] = record.get("text") or ""
    return citation


class _CitationIndex:
    """Assign one citation number per document, even when search returns several chunks."""

    def __init__(self) -> None:
        self.hits: list[dict[str, Any]] = []
        self.sources: list[dict[str, Any]] = []
        self.by_doc: dict[str, dict[str, Any]] = {}

    def add(self, packed: dict[str, Any]) -> dict[str, Any]:
        hit = dict(packed)
        self.hits.append(hit)
        doc_id = str(packed.get("doc_id") or "")
        if not doc_id:
            return hit
        existing = self.by_doc.get(doc_id)
        excerpt = str(packed.get("excerpt") or "")
        if existing is None:
            item = dict(packed)
            item["n"] = len(self.sources) + 1
            self.by_doc[doc_id] = item
            self.sources.append(item)
            hit["n"] = item["n"]
            return hit
        hit["n"] = existing["n"]
        if excerpt and packed.get("section"):
            previous = str(existing.get("excerpt") or "")
            existing["excerpt"] = f"{previous}\n{excerpt}".strip() if previous else excerpt
        elif excerpt and not existing.get("excerpt"):
            existing["excerpt"] = excerpt
        return hit


def _annotate_tool_payload(payload: dict[str, Any], index: _CitationIndex) -> dict[str, Any]:
    # Put the stable document number on every citation the model sees.
    annotated = dict(payload)
    results = []
    for item in payload.get("results") or []:
        row = dict(item)
        citation = dict(row.get("citation") or {})
        source = index.by_doc.get(str(citation.get("doc_id") or ""))
        if source:
            citation["n"] = source["n"]
        row["citation"] = citation
        results.append(row)
    if "results" in payload:
        annotated["results"] = results
    document = payload.get("document")
    if isinstance(document, dict):
        annotated_document = dict(document)
        source = index.by_doc.get(str(document.get("doc_id") or ""))
        if source:
            annotated_document["n"] = source["n"]
        annotated["document"] = annotated_document
    records = []
    for record in payload.get("records") or []:
        row = dict(record)
        citation = dict(row.get("citation") or {})
        source = index.by_doc.get(str(citation.get("doc_id") or ""))
        if source:
            citation["n"] = source["n"]
        row["citation"] = citation
        records.append(row)
    if "records" in payload:
        annotated["records"] = records
    return annotated


def _query_records_args(
    user_id: str,
    question: str,
    employee_id: str = "",
) -> dict[str, str]:
    # A question that names another employee must not fall back to the session contract.
    requested = (employee_id or "").strip()
    if requested:
        return {"employee_id": resolve_employee_ref(requested) or requested}
    others = [item for item in employee_ids_in_text(question) if item != user_id]
    if len(others) == 1:
        return {"employee_id": others[0]}
    return {}


async def _ask_mcp_only(user_id: str, question: str) -> dict[str, Any]:
    """Fallback when Claude is unavailable: live records, otherwise the top search hit."""
    async with Client(_server_params(user_id)) as client:
        trace: list[dict[str, Any]] = []
        if PERSONAL_QUERY.search(question):
            live = await client.call_tool("query_records", _query_records_args(user_id, question))
            live_payload = _tool_payload(live)
            trace.append({"tool": "query_records", "payload": live_payload})
            records = live_payload.get("records") or []
            if records:
                citation = _citation_from_record(records[0])
                citation["n"] = 1
                return {
                    "answer": format_cited_answer(citation["excerpt"], citation, 1),
                    "sources": [citation],
                    "tool_trace": trace,
                }
            discarded = live_payload.get("discarded") or []
            if any(item.get("reason") == "permissions" for item in discarded):
                return {
                    "answer": "Non hai i permessi per leggere questo contratto.",
                    "sources": [],
                    "tool_trace": trace,
                }
        search = await client.call_tool("search_knowledge", {"query": question, "limit": 5})
        payload = _tool_payload(search)
        trace.append({"tool": "search_knowledge", "payload": payload})
        results = payload.get("results") or []
        if not results:
            return {
                "answer": "Non ho trovato una fonte nella knowledge base per questa domanda.",
                "sources": [],
                "tool_trace": trace,
            }
        top = results[0]
        citation = dict(top["citation"])
        citation["n"] = 1
        citation["excerpt"] = top.get("text") or ""
        return {
            "answer": format_cited_answer(citation["excerpt"], citation, 1),
            "sources": [citation],
            "tool_trace": trace,
        }


async def _ask_claude(user_id: str, question: str) -> dict[str, Any]:
    """Let Claude call MCP tools for up to six rounds, then keep the cited sources."""
    from anthropic import AsyncAnthropic

    model = os.environ.get("ANTHROPIC_MODEL", "claude-haiku-5-5")
    trace: list[dict[str, Any]] = []
    index = _CitationIndex()

    async with AsyncAnthropic() as client:
        async with Client(_server_params(user_id)) as mcp_client:
            listed = await mcp_client.list_tools()
            tools = [
                {
                    "name": tool.name,
                    "description": tool.description or "",
                    "input_schema": tool.input_schema,
                }
                for tool in listed.tools
            ]
            messages: list[dict[str, Any]] = [{"role": "user", "content": question}]
            answer = ""
            # Each round either returns a final answer or more tool calls.
            for _ in range(6):
                response = await client.messages.create(
                    model=model,
                    max_tokens=1200,
                    system=SYSTEM_PROMPT,
                    tools=tools,
                    messages=messages,
                )
                tool_uses = [block for block in response.content if block.type == "tool_use"]
                text_blocks = [block.text for block in response.content if block.type == "text"]
                if text_blocks:
                    answer = "\n".join(text_blocks)
                if response.stop_reason != "tool_use" or not tool_uses:
                    break
                messages.append({"role": "assistant", "content": response.content})
                tool_results = []
                for call in tool_uses:
                    arguments = dict(call.input or {})
                    if call.name == "query_records":
                        arguments = _query_records_args(
                            user_id,
                            question,
                            str(arguments.get("employee_id") or ""),
                        )
                    result = await mcp_client.call_tool(call.name, arguments)
                    structured = _tool_payload(result)
                    trace.append({"tool": call.name, "input": arguments, "payload": structured})
                    for item in structured.get("results") or []:
                        citation = item.get("citation")
                        if citation:
                            packed = dict(citation)
                            packed["excerpt"] = item.get("text") or ""
                            index.add(packed)
                    document = structured.get("document")
                    if document:
                        index.add(
                            {
                                "doc_id": document.get("doc_id"),
                                "title": document.get("title"),
                                "version": document.get("version"),
                                "updated_at": document.get("updated_at"),
                                "excerpt": document.get("content") or "",
                            }
                        )
                    for record in structured.get("records") or []:
                        citation = record.get("citation")
                        if citation:
                            index.add(_citation_from_record(record))
                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": call.id,
                            "content": json.dumps(
                                _annotate_tool_payload(structured, index),
                                ensure_ascii=False,
                            ),
                        }
                    )
                messages.append({"role": "user", "content": tool_results})
            if not answer:
                answer = "Non ho trovato una fonte nella knowledge base per questa domanda."
            answer, used = _finalize_cited_answer(answer, index.hits, index.sources)
            return {"answer": answer, "sources": used, "tool_trace": trace}


CITATION_MARK = re.compile(r"\[(\d+)\]")
FONTI_HEADER = re.compile(
    r"^\s*(?:\*\*)?fonti(?:\s+utilizzate)?\s*:?\s*(?:\*\*)?\s*$",
    re.IGNORECASE,
)
FONTI_ITEM = re.compile(r"^\s*(?:[-*]\s*)?(?:\[(\d+)\]|(\d+)[\.\)])\s+(.*\S)\s*$")
TOKEN = re.compile(r"[a-zàèéìòù0-9]{4,}", re.IGNORECASE)


def _cited_numbers(answer: str) -> list[int]:
    found: list[int] = []
    for match in CITATION_MARK.finditer(answer or ""):
        number = int(match.group(1))
        if number not in found:
            found.append(number)
    return found


def _normalize_label(value: str) -> str:
    text = re.sub(r"[*_`]", "", value or "").lower()
    return " ".join(text.split())


def _tokens(text: str) -> set[str]:
    return {match.group(0).lower() for match in TOKEN.finditer(text or "")}


def _parse_fonti(answer: str) -> dict[int, str]:
    labels: dict[int, str] = {}
    in_fonti = False
    for line in (answer or "").splitlines():
        stripped = line.strip()
        if FONTI_HEADER.match(stripped):
            in_fonti = True
            continue
        if not in_fonti:
            continue
        match = FONTI_ITEM.match(stripped.lstrip("> ").strip())
        if not match:
            continue
        number = int(match.group(1) or match.group(2))
        labels[number] = match.group(3)
    return labels


def _match_source_label(label: str, sources: list[dict[str, Any]]) -> dict[str, Any] | None:
    ranked: list[tuple[int, dict[str, Any]]] = []
    lowered = (label or "").lower()
    normalized = _normalize_label(label)
    for source in sources:
        doc_id = str(source.get("doc_id") or "")
        title = _normalize_label(str(source.get("title") or ""))
        if doc_id and doc_id.lower() in lowered:
            ranked.append((len(doc_id) + 1000, source))
        elif title and title in normalized:
            ranked.append((len(title), source))
    if not ranked:
        return None
    ranked.sort(key=lambda item: item[0], reverse=True)
    return ranked[0][1]


def _source_by_number(sources: list[dict[str, Any]], number: int) -> dict[str, Any] | None:
    for source in sources:
        if int(source.get("n") or 0) == number:
            return source
    if 1 <= number <= len(sources):
        return sources[number - 1]
    return None


def _citation_quote_contexts(answer: str) -> dict[int, str]:
    # Use only the quote line that carries [n], so an earlier source cannot steal a later citation.
    contexts: dict[int, str] = {}
    for line in (answer or "").splitlines():
        stripped = line.strip()
        if not stripped.startswith(">"):
            continue
        for match in CITATION_MARK.finditer(stripped):
            number = int(match.group(1))
            contexts[number] = f"{contexts.get(number, '')} {stripped}".strip()
    return contexts


def _match_source_excerpt(text: str, sources: list[dict[str, Any]]) -> dict[str, Any] | None:
    query = _tokens(text)
    if len(query) < 3:
        return None
    scored: list[tuple[int, dict[str, Any]]] = []
    for source in sources:
        excerpt = f"{source.get('title') or ''} {source.get('excerpt') or ''}"
        scored.append((len(query & _tokens(excerpt)), source))
    scored.sort(key=lambda item: item[0], reverse=True)
    if not scored or scored[0][0] < 3:
        return None
    if len(scored) > 1 and scored[0][0] == scored[1][0]:
        return None
    return scored[0][1]


def _resolve_citation_sources(
    answer: str,
    hits: list[dict[str, Any]],
    sources: list[dict[str, Any]],
) -> dict[int, dict[str, Any]]:
    # Prefer the model's Fonti labels, then the quote on that citation, then document numbers.
    resolved: dict[int, dict[str, Any]] = {}
    cleaned = strip_source_list(answer)
    fonti = _parse_fonti(answer)
    contexts = _citation_quote_contexts(cleaned)
    cited = _cited_numbers(cleaned)
    hit_numbering = bool(cited) and max(cited) > len(sources) and len(hits) > len(sources)
    for number in cited:
        source = None
        if number in fonti:
            source = _match_source_label(fonti[number], sources)
        numbered = None
        if hit_numbering and 1 <= number <= len(hits):
            hit = hits[number - 1]
            numbered = next(
                (item for item in sources if item.get("doc_id") == hit.get("doc_id")),
                None,
            )
        else:
            numbered = _source_by_number(sources, number)
        quote_match = _match_source_excerpt(contexts.get(number) or "", sources)
        if source is None and quote_match is not None:
            source = quote_match
        if source is None:
            source = numbered
        if source is not None:
            resolved[number] = source
    return resolved


def _rewrite_citations(answer: str, mapping: dict[int, int]) -> str:
    def replace(match: re.Match[str]) -> str:
        old = int(match.group(1))
        new = mapping.get(old)
        return f"[{new}]" if new is not None else match.group(0)

    return CITATION_MARK.sub(replace, answer)


def _finalize_cited_answer(
    answer: str,
    hits: list[dict[str, Any]],
    sources: list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]]]:
    # Collapse duplicate document citations, then keep only the sources the answer used.
    answer = normalize_citation_marks(answer)
    resolved = _resolve_citation_sources(answer, hits, sources)
    cleaned = strip_source_list(answer)
    used: list[dict[str, Any]] = []
    mapping: dict[int, int] = {}
    seen: dict[str, int] = {}
    for old in _cited_numbers(cleaned):
        source = resolved.get(old)
        if source is None:
            continue
        doc_id = str(source.get("doc_id") or "")
        if not doc_id:
            continue
        if doc_id not in seen:
            item = dict(source)
            item["n"] = len(used) + 1
            used.append(item)
            seen[doc_id] = item["n"]
        mapping[old] = seen[doc_id]
    if not used:
        used = _sources_used_in_answer(cleaned, sources)
        mapping = {int(source.get("n") or index): int(source["n"]) for index, source in enumerate(used, start=1)}
    rewritten = _collapse_repeated_citations(_rewrite_citations(cleaned, mapping))
    rewritten, used = _drop_unused_employee_citations(rewritten, used)
    rewritten = _ensure_quoted_citations(rewritten, used)
    rewritten = _relabel_citations_by_context(rewritten, used)
    rewritten = _collapse_repeated_citations(rewritten)
    rewritten, used = _keep_cited_sources(rewritten, used)
    return rewritten, used


CONTRACT_FACT = re.compile(
    r"stipend|salary|retribuz|ferie residue|a disposizione|contratto|contract|"
    r"leave_available|\bral\b|mensil",
    re.IGNORECASE,
)


def _drop_unused_employee_citations(
    answer: str,
    sources: list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]]]:
    # A smart-working answer should not quote the live contract unless the answer used those facts.
    lead = "\n".join(
        line for line in (answer or "").splitlines() if not line.strip().startswith(">")
    )
    if CONTRACT_FACT.search(lead):
        return answer, sources
    kept = [
        source
        for source in sources
        if not str(source.get("doc_id") or "").startswith("employees:")
    ]
    dropped = [
        source
        for source in sources
        if str(source.get("doc_id") or "").startswith("employees:")
    ]
    lines: list[str] = []
    quote_block: list[str] = []

    def flush_quote() -> None:
        if not quote_block:
            return
        text = " ".join(quote_block).lower()
        employee_quote = "dati contrattuali" in text or _match_source_excerpt(text, dropped) is not None
        if not employee_quote:
            lines.extend(quote_block)
        quote_block.clear()

    for line in (answer or "").splitlines():
        if line.strip().startswith(">"):
            quote_block.append(line)
            continue
        flush_quote()
        lines.append(line)
    flush_quote()
    return "\n".join(lines), kept


def _relabel_citations_by_context(answer: str, sources: list[dict[str, Any]]) -> str:
    # A quote belongs to the document whose text it repeats, even if the model reused [2].
    if not sources:
        return answer
    lines: list[str] = []
    for line in (answer or "").splitlines():
        if not CITATION_MARK.search(line):
            lines.append(line)
            continue
        source = _match_source_excerpt(CITATION_MARK.sub("", line), sources)
        if source is None:
            lines.append(line)
            continue
        number = int(source.get("n") or 0)
        lines.append(CITATION_MARK.sub(f"[{number}]", line))
    return "\n".join(lines)


def _keep_cited_sources(
    answer: str,
    sources: list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]]]:
    cited = set(_cited_numbers(answer))
    kept = [source for source in sources if int(source.get("n") or 0) in cited] or list(sources)
    mapping: dict[int, int] = {}
    renumbered: list[dict[str, Any]] = []
    for index, source in enumerate(kept, start=1):
        mapping[int(source.get("n") or index)] = index
        item = dict(source)
        item["n"] = index
        renumbered.append(item)
    return _rewrite_citations(answer, mapping), renumbered


def _collapse_repeated_citations(answer: str) -> str:
    # After two sections of the same document collapse to [1], drop the repeated marker.
    return re.sub(r"(\[\d+\])(?:\s*\1)+", r"\1", answer)


def _sources_used_in_answer(answer: str, sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # Keep sources the answer numbered. If none were numbered, keep the first source.
    used: list[dict[str, Any]] = []
    cited = set(_cited_numbers(answer))
    for index, source in enumerate(sources, start=1):
        number = int(source.get("n") or index)
        if number in cited:
            item = dict(source)
            item["n"] = len(used) + 1
            used.append(item)
    if used:
        return used
    if not sources:
        return []
    first = dict(sources[0])
    first["n"] = 1
    return [first]


def _ensure_quoted_citations(answer: str, sources: list[dict[str, Any]]) -> str:
    # If the model omitted [n] or the quoted passage, append them from the tool results.
    if not sources:
        return answer
    quoted = answer
    missing = []
    for index, source in enumerate(sources, start=1):
        number = int(source.get("n") or index)
        if f"[{number}]" not in quoted:
            missing.append((number, source))
    if ">" not in quoted or missing:
        blocks = [quoted.rstrip()]
        for number, source in missing or [
            (int(source.get("n") or index), source)
            for index, source in enumerate(sources, start=1)
        ]:
            excerpt = quote_passage(
                str(source.get("excerpt") or ""),
                title=str(source.get("title") or ""),
                section=str(source.get("section") or ""),
            )
            if excerpt:
                blocks.append(format_cited_answer(excerpt, source, number).split("\n\n", 1)[-1])
            else:
                blocks.append(f"> [{number}]")
        quoted = "\n\n".join(block for block in blocks if block)
    return quoted


async def ask_async(user_id: str, question: str) -> dict[str, Any]:
    # Prefer Claude. Fall back to MCP-only answers if the API call fails.
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            result = await _ask_claude(user_id, question)
        except BaseException as exc:
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                raise
            result = await _ask_mcp_only(user_id, question)
    else:
        result = await _ask_mcp_only(user_id, question)
    result["answer"] = strip_source_list(
        compact_source_attribution(
            normalize_citation_marks(
                strip_echoed_question(str(result.get("answer") or ""), question)
            )
        )
    )
    return result


def ask(user_id: str, question: str) -> dict[str, Any]:
    return asyncio.run(ask_async(user_id, question))
