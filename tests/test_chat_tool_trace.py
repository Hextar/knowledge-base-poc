"""Requirement 5.5: each chat answer shows the tools used for that message."""

from __future__ import annotations

from pathlib import Path

from agent.hr_assistant import ask
from app.chat.tools import outline_tool_call, render_tool_outline, summarize_tool_call

ROOT = Path(__file__).resolve().parent.parent
CHAT = ROOT / "app" / "chat" / "app.py"


def test_assistant_returns_the_tools_used_for_the_answer(kb_env: Path) -> None:
    result = ask("liam", "How many remote work days can I take?")
    trace = result.get("tool_trace") or []
    assert trace, "the assistant must report which tools produced the answer"
    assert any(step.get("tool") == "search_knowledge" for step in trace)
    discarded = []
    for step in trace:
        discarded.extend((step.get("payload") or {}).get("discarded") or [])
    reasons = {item.get("doc_id"): item.get("reason") for item in discarded}
    assert reasons.get("policies:smart-working-italia") == "region"


def test_summarize_tool_call_counts_returned_and_exclusion_reasons() -> None:
    summary = summarize_tool_call(
        {
            "tool": "search_knowledge",
            "payload": {
                "results": [{"citation": {"doc_id": "policies:smart-working-canada"}}],
                "discarded": [
                    {"doc_id": "policies:smart-working-italia", "reason": "region"},
                    {"doc_id": "policies:fasce-retributive", "reason": "permissions"},
                    {"doc_id": "policies:smart-working-italia-2023", "reason": "region"},
                ],
            },
        }
    )
    assert summary["tool"] == "search_knowledge"
    assert summary["returned"] == 1
    assert summary["discarded"] == 3
    assert summary["reasons"] == {"region": 2, "permissions": 1}


def test_tool_outline_uses_readable_labels_and_explanations() -> None:
    outline = outline_tool_call(
        {
            "tool": "search_knowledge",
            "payload": {
                "results": [{"citation": {"doc_id": "policies:smart-working-canada"}}],
                "discarded": [
                    {"doc_id": "policies:smart-working-italia", "reason": "region"},
                    {"doc_id": "policies:fasce-retributive", "reason": "permissions"},
                    {"doc_id": "policies:smart-working-italia-2023", "reason": "validity"},
                    {"doc_id": "policies:ferie-italia", "reason": "region"},
                ],
            },
        }
    )
    assert outline["title"] == "Ricerca nella knowledge base"
    assert outline["help"]
    assert "search_knowledge" not in outline["title"]
    labels = [item["label"] for item in outline["items"]]
    assert any("restituit" in label.lower() for label in labels)
    assert any("esclus" in label.lower() for label in labels)
    excluded = next(item for item in outline["items"] if "esclus" in item["label"].lower())
    child_labels = [child["label"] for child in excluded["children"]]
    assert any("regione" in label.lower() for label in child_labels)
    assert any("permess" in label.lower() for label in child_labels)
    assert any("validità" in label.lower() for label in child_labels)
    assert all(item.get("help") for item in outline["items"])
    assert all(child.get("help") for child in excluded["children"])
    joined = " ".join(child_labels)
    assert "region (" not in joined
    assert "permissions (" not in joined
    assert "validity (" not in joined


def test_tool_outline_html_is_an_outline_with_info_icons() -> None:
    html = render_tool_outline(
        outline_tool_call(
            {
                "tool": "search_knowledge",
                "payload": {
                    "results": [{"citation": {"doc_id": "policies:smart-working-canada"}}],
                    "discarded": [
                        {"doc_id": "policies:smart-working-italia", "reason": "region"},
                    ],
                },
            }
        )
    )
    assert "Ricerca nella knowledge base" in html
    assert "trace-outline" in html
    assert "trace-info" in html
    assert ">i<" in html or ">i</" in html
    assert "search_knowledge" not in html.split("trace-info", 1)[0]
    assert "Motivi di esclusione" not in html
    assert "Restituiti:" not in html
    assert "trace-tip" in html
    assert "Cerca i documenti HR pertinenti alla domanda" in html
    assert "Documenti visibili a questo utente" in html
    assert "Il documento vale per un altro paese" in html


def test_chat_keeps_tool_trace_on_each_assistant_message() -> None:
    source = CHAT.read_text(encoding="utf-8")
    assert '"tool_trace": result.get("tool_trace")' in source or '"tool_trace": result.get("tool_trace") or []' in source
    assert "list_audit" not in source


def test_chat_shows_tools_inside_each_assistant_message() -> None:
    source = CHAT.read_text(encoding="utf-8")
    assert 'if message["role"] == "assistant"' in source or "message['role'] == 'assistant'" in source
    assert "Dietro le quinte" in source
    assert "render_tool_outline" in source
    assert "Restituiti:" not in source
    assert "Motivi di esclusione" not in source
    assert ".trace-info:hover .trace-tip" in source
    assert ".trace-info:focus .trace-tip" in source
    # The global panel after the conversation is gone: the expander lives in the message loop.
    message_loop = source.split("for message_index, message in enumerate(st.session_state", 1)[1]
    after_loop = message_loop.split("question = st.chat_input", 1)[1]
    assert 'st.expander("Dietro le quinte"' not in after_loop
    assert 'st.expander("Dietro le quinte"' in message_loop.split("question = st.chat_input", 1)[0]
