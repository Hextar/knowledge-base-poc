"""Chat shows a temporary skeleton in the assistant bubble while the answer loads."""

from __future__ import annotations

from pathlib import Path

CHAT = Path(__file__).resolve().parent.parent / "app" / "chat" / "app.py"


def test_chat_shows_an_animated_skeleton_while_waiting_for_the_answer() -> None:
    source = CHAT.read_text(encoding="utf-8")
    assert "st.skeleton" in source
    waiting = source.split("pending_question", 1)[1]
    assert "st.skeleton" in waiting
    assert 'st.chat_message("assistant"' in waiting or "st.chat_message('assistant'" in waiting
    assert "assistant_avatar()" in waiting


def test_user_question_appears_before_the_assistant_starts_answering() -> None:
    source = CHAT.read_text(encoding="utf-8")
    submit = source.split("question = st.chat_input", 1)[1]
    pending_set = submit.index("pending_question")
    ask_at = submit.index("ask(")
    assert pending_set < ask_at
    assert "st.rerun()" in submit[:ask_at]


def test_changing_user_clears_a_pending_answer() -> None:
    source = CHAT.read_text(encoding="utf-8")
    identity_reset = source.split('st.session_state.get("session_user") != selected', 1)[1]
    identity_reset = identity_reset.split('if "messages" not in st.session_state', 1)[0]
    assert "pending_question" in identity_reset
