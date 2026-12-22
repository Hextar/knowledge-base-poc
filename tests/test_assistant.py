"""Requirement 5.4: answers cite sources and refuse to invent when none exist."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from agent.hr_assistant import ask
from tests.employee_fixtures import write_employees

ROOT = Path(__file__).resolve().parent.parent
ASSISTANT = ROOT / "agent" / "hr_assistant.py"


def test_assistant_does_not_import_the_chat_package() -> None:
    source = ASSISTANT.read_text(encoding="utf-8")
    assert "app.chat" not in source
    assert "from app." not in source


def test_assistant_imports_when_streamlit_puts_the_chat_dir_first_on_sys_path() -> None:
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    probe = f"""
import sys
from pathlib import Path
root = Path({str(ROOT)!r})
sys.path.insert(0, str(root / "app" / "chat"))
import agent.hr_assistant as assistant
assert callable(assistant.ask)
"""
    result = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_assistant_cites_title_and_version(kb_env: Path) -> None:
    result = ask("giulia", "Quanti giorni di smart working posso fare?")
    assert result["sources"]
    top = result["sources"][0]
    assert top["title"]
    assert top["version"] >= 1
    assert "[1]" in result["answer"]
    assert "3 giorni" in result["answer"]


def test_assistant_says_when_no_source_exists(kb_env: Path) -> None:
    result = ask("giulia", "Qual è la ricetta della pizza margherita aziendale?")
    assert result["sources"] == []
    assert "fonte" in result["answer"].lower() or "knowledge" in result["answer"].lower()


def test_vacation_entitlement_searches_the_policy_without_a_model(
    kb_env: Path, monkeypatch
) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    result = ask("liam", "How many vacation days do I have in Canada?")
    tools = [step.get("tool") for step in result.get("tool_trace") or []]
    assert tools == ["search_knowledge"]
    assert result["sources"][0]["doc_id"] != "employees:liam"
    assert "statutory" in result["answer"].lower() or "15" in result["answer"]


def test_leave_entitlement_prompt_does_not_replace_the_policy() -> None:
    from agent.hr_assistant import SYSTEM_PROMPT

    assert "search_knowledge" in SYSTEM_PROMPT
    assert "leave_available" in SYSTEM_PROMPT
    assert "holidays" in SYSTEM_PROMPT
    assert "annual entitlement" in SYSTEM_PROMPT
    assert "Remaining days" in SYSTEM_PROMPT


def test_prompt_treats_returned_tool_text_as_already_authorized() -> None:
    from agent.hr_assistant import SYSTEM_PROMPT

    assert "permissions have already been applied" in SYSTEM_PROMPT
    assert "get_document" in SYSTEM_PROMPT
    assert "discarded" in SYSTEM_PROMPT
    assert "citation n from the tool results" in SYSTEM_PROMPT
    assert "Chunks of the same document share that n" in SYSTEM_PROMPT


def test_hr_can_ask_for_another_employee_salary_without_a_model(
    kb_env: Path, monkeypatch
) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    write_employees(kb_env)
    result = ask("sara", "Qual è lo stipendio di Giulia?")
    assert result["sources"]
    assert result["sources"][0]["doc_id"] == "employees:giulia"
    assert "42000" in result["answer"] or "42.000" in result["answer"]
    assert "55000" not in result["answer"]
    tools = [step.get("tool") for step in result.get("tool_trace") or []]
    assert "query_records" in tools


def test_employee_asking_for_another_salary_is_refused_without_a_model(
    kb_env: Path, monkeypatch
) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    write_employees(kb_env)
    result = ask("giulia", "Qual è lo stipendio di Liam?")
    assert "68000" not in result["answer"]
    assert "68.000" not in result["answer"]
    assert all(source.get("doc_id") != "employees:liam" for source in result["sources"])


def test_assistant_without_a_model_cites_the_live_contract(
    kb_env: Path, monkeypatch
) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    write_employees(kb_env)
    result = ask("giulia", "quale' il mio stipendio mensile?")
    assert result["sources"]
    assert result["sources"][0]["doc_id"] == "employees:giulia"
    assert "42000" in result["answer"] or "42.000" in result["answer"]
    assert "rimborsi" not in result["answer"].lower()
    assert "[1]" in result["answer"]
    tools = [step.get("tool") for step in result.get("tool_trace") or []]
    assert "query_records" in tools


def test_personal_questions_go_to_claude_when_a_key_is_set(
    kb_env: Path, monkeypatch
) -> None:
    write_employees(kb_env)
    called: dict[str, str] = {}

    async def fake_claude(user_id: str, question: str) -> dict:
        called["user_id"] = user_id
        called["question"] = question
        return {
            "answer": "Hai 12 giorni di ferie a disposizione. [1]",
            "sources": [
                {
                    "doc_id": "employees:giulia",
                    "title": "Contratto di Giulia",
                    "version": 1,
                }
            ],
            "tool_trace": [{"tool": "query_records", "payload": {"records": [{}]}}],
        }

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr("agent.hr_assistant._ask_claude", fake_claude)
    result = ask("giulia", "Quanto giorni di ferie ho a disposizione?")
    assert called["user_id"] == "giulia"
    assert "ferie" in called["question"]
    assert result["sources"][0]["doc_id"] == "employees:giulia"


def test_claude_client_is_closed_after_each_answer(kb_env: Path, monkeypatch) -> None:
    closed: list[bool] = []

    class FakeMessages:
        async def create(self, **kwargs):
            class Block:
                type = "text"
                text = "Puoi fare 3 giorni di smart working a settimana. [1]"

            class Response:
                content = [Block()]
                stop_reason = "end_turn"

            return Response()

    class FakeAnthropic:
        def __init__(self, *args, **kwargs) -> None:
            self.messages = FakeMessages()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            closed.append(True)

        async def close(self) -> None:
            closed.append(True)

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr("anthropic.AsyncAnthropic", FakeAnthropic)
    result = ask("giulia", "Quanti giorni di smart working posso fare?")
    assert result["answer"]
    assert closed, "AsyncAnthropic must be closed before the event loop ends"


def test_claude_failure_falls_back_to_the_live_contract(
    kb_env: Path, monkeypatch
) -> None:
    write_employees(kb_env)

    async def broken_claude(user_id: str, question: str) -> dict:
        raise RuntimeError("model unavailable")

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr("agent.hr_assistant._ask_claude", broken_claude)
    result = ask("giulia", "quale' il mio stipendio mensile?")
    assert result["sources"]
    assert result["sources"][0]["doc_id"] == "employees:giulia"
    assert "42000" in result["answer"] or "42.000" in result["answer"]

