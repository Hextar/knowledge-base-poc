"""Requirement 5.5: each chat answer shows the tools used for that message."""

from __future__ import annotations

from pathlib import Path

from agent.hr_assistant import ask
from app.chat_tools import summarize_tool_call

ROOT = Path(__file__).resolve().parent.parent
CHAT = ROOT / "app" / "chat.py"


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


def test_chat_keeps_tool_trace_on_each_assistant_message() -> None:
    source = CHAT.read_text(encoding="utf-8")
    assert '"tool_trace": result.get("tool_trace")' in source or '"tool_trace": result.get("tool_trace") or []' in source
    assert "list_audit" not in source


def test_chat_shows_tools_inside_each_assistant_message() -> None:
    source = CHAT.read_text(encoding="utf-8")
    assert 'if message["role"] == "assistant"' in source or "message['role'] == 'assistant'" in source
    assert "Dietro le quinte" in source
    assert "summarize_tool_call" in source
    # The global panel after the conversation is gone: the expander lives in the message loop.
    message_loop = source.split("for message in st.session_state", 1)[1]
    after_loop = message_loop.split("question = st.chat_input", 1)[1]
    assert 'st.expander("Dietro le quinte"' not in after_loop
    assert 'st.expander("Dietro le quinte"' in message_loop.split("question = st.chat_input", 1)[0]
