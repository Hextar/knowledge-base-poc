"""HR assistant: Claude calls MCP tools; identity is the subprocess session."""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
from typing import Any

from mcp import Client, StdioServerParameters

from agent.format import compact_source_attribution, format_cited_answer, strip_echoed_question

SYSTEM_PROMPT = """You are the HR assistant. Use only the MCP tools.
Answer in the language of the question.
Do not repeat the user's question: answer directly.
Use Markdown: bold for the key facts.
After the answer, quote the source passage in a Markdown block that starts with >.
Cite every statement with [n]. Title, version, and time belong in the numbered sources.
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


async def _ask_mcp_only(user_id: str, question: str) -> dict[str, Any]:
    """Fallback when Claude is unavailable: live records, otherwise the top search hit."""
    async with Client(_server_params(user_id)) as client:
        trace: list[dict[str, Any]] = []
        if PERSONAL_QUERY.search(question):
            live = await client.call_tool("query_records", {})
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

    model = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-5")
    trace: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []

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
                    result = await mcp_client.call_tool(call.name, call.input or {})
                    payload_text = _tool_text(result)
                    structured = _tool_payload(result)
                    trace.append({"tool": call.name, "input": call.input, "payload": structured})
                    for item in structured.get("results") or []:
                        citation = item.get("citation")
                        if citation:
                            packed = dict(citation)
                            packed["excerpt"] = item.get("text") or ""
                            sources.append(packed)
                    document = structured.get("document")
                    if document:
                        sources.append(
                            {
                                "doc_id": document.get("doc_id"),
                                "title": document.get("title"),
                                "version": document.get("version"),
                                "updated_at": document.get("updated_at"),
                            }
                        )
                    for record in structured.get("records") or []:
                        citation = record.get("citation")
                        if citation:
                            packed = _citation_from_record(record)
                            packed["n"] = len(sources) + 1
                            sources.append(packed)
                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": call.id,
                            "content": payload_text,
                        }
                    )
                messages.append({"role": "user", "content": tool_results})
            if not answer:
                answer = "Non ho trovato una fonte nella knowledge base per questa domanda."
            # Keep the first citation per document, then drop sources the answer did not use.
            unique: list[dict[str, Any]] = []
            seen: set[str] = set()
            for source in sources:
                doc_id = str(source.get("doc_id") or "")
                if doc_id and doc_id not in seen:
                    seen.add(doc_id)
                    unique.append(source)
            used = _sources_used_in_answer(answer, unique)
            answer = _ensure_quoted_citations(answer, used)
            return {"answer": answer, "sources": used, "tool_trace": trace}


def _sources_used_in_answer(answer: str, sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # Keep sources the answer numbered. If none were numbered, keep the first source.
    used: list[dict[str, Any]] = []
    for index, source in enumerate(sources, start=1):
        if f"[{index}]" in (answer or ""):
            item = dict(source)
            item["n"] = index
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
            excerpt = str(source.get("excerpt") or "")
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
    result["answer"] = compact_source_attribution(
        strip_echoed_question(str(result.get("answer") or ""), question)
    )
    return result


def ask(user_id: str, question: str) -> dict[str, Any]:
    return asyncio.run(ask_async(user_id, question))
