"""Employee chat frontend: session identity, cited answers, per-message tools."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
_root = str(ROOT)
if _root in sys.path:
    sys.path.remove(_root)
sys.path.insert(0, _root)

st.set_page_config(
    page_title="Assistente HR",
    page_icon="💬",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      .stApp { background: #f6f1e8; }
      h1, h2, h3 { color: #1d4a42; font-family: Georgia, serif; }
      .chat-banner {
        background: #1d4a42;
        color: #f6f1e8;
        padding: 0.85rem 1.1rem;
        border-radius: 16px;
        margin-bottom: 1rem;
      }
      .chat-banner small { color: #d7ebe4; }
      [data-testid="stChatMessage"] {
        background: #fffaf3;
        border: 1px solid #e4d8c4;
        border-radius: 14px;
        padding: 16px;
      }
      [data-testid="stChatMessage"] img,
      [data-testid="stImage"] img {
        border-radius: 50%;
      }
      [data-testid="stChatMessage"] p {
        font-size: 1.02rem;
        line-height: 1.55;
        color: #1d2a27;
      }
      [class*="st-key-extract-"] {
        margin: 0.85rem 0 0.4rem;
        padding: 0.75rem 0.95rem 0.55rem;
        border-left: 4px solid #1d4a42;
        background: #f3efe4;
        border-radius: 0 12px 12px 0;
        color: #31443f;
      }
      [class*="st-key-extract-"] p {
        margin: 0;
        font-family: Georgia, serif;
        font-size: 0.98rem;
        color: #31443f;
      }
      [class*="st-key-cite-"] {
        margin-top: 0.45rem;
      }
      [class*="st-key-cite-"] button {
        min-height: 1.85rem !important;
        padding: 0.15rem 0.65rem !important;
        background: #fffaf3 !important;
        border: 1px solid #1d4a42 !important;
        border-radius: 999px !important;
        color: #1d4a42 !important;
        font-weight: 700 !important;
        box-shadow: none !important;
        cursor: pointer !important;
      }
      [class*="st-key-cite-"] button p {
        color: inherit !important;
      }
      [class*="st-key-cite-"] button:hover {
        background: #1d4a42 !important;
        color: #f6f1e8 !important;
      }
      .trace-outline {
        color: #1d2a27;
        font-size: 0.95rem;
      }
      .trace-title,
      .trace-row {
        display: flex;
        align-items: center;
        gap: 0.4rem;
      }
      .trace-title {
        font-weight: 700;
        color: #1d4a42;
        margin-bottom: 0.35rem;
      }
      .trace-outline ul {
        margin: 0.15rem 0 0.15rem 1.1rem;
        padding: 0;
      }
      .trace-outline li {
        margin: 0.2rem 0;
      }
      .trace-info {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        position: relative;
        width: 1.05rem;
        height: 1.05rem;
        border: 1px solid #1d4a42;
        border-radius: 50%;
        color: #1d4a42;
        font-size: 0.72rem;
        font-style: italic;
        font-family: Georgia, serif;
        line-height: 1;
        cursor: help;
        flex: 0 0 auto;
      }
      .trace-tip {
        display: none;
        position: absolute;
        left: 1.35rem;
        top: 50%;
        transform: translateY(-50%);
        z-index: 30;
        width: max-content;
        max-width: 16.5rem;
        padding: 0.45rem 0.6rem;
        background: #1d4a42;
        color: #f6f1e8;
        border-radius: 8px;
        font-size: 0.78rem;
        font-style: normal;
        font-family: "Source Sans Pro", sans-serif;
        line-height: 1.35;
        box-shadow: 0 6px 16px rgba(29, 74, 66, 0.18);
        white-space: normal;
      }
      .trace-info:hover .trace-tip,
      .trace-info:focus .trace-tip,
      .trace-info:focus-within .trace-tip {
        display: block;
      }
      [data-testid="stExpander"] details,
      [data-testid="stExpanderDetails"],
      [data-testid="stChatMessage"] {
        overflow: visible !important;
      }
      header[data-testid="stHeader"] { display: none; }
      .stApp { padding-top: 0; }
      .stMainBlockContainer { padding: 2rem; }
      .st-key-identity-row [data-testid="stHorizontalBlock"] {
        gap: 8px !important;
        align-items: center;
        flex-wrap: nowrap !important;
      }
      .st-key-identity-row [data-testid="stColumn"]:first-child {
        flex: 0 0 56px !important;
        width: 56px !important;
        min-width: 56px !important;
        max-width: 56px !important;
      }
      .st-key-identity-row [data-testid="stColumn"]:nth-child(2) {
        flex: 1 1 auto !important;
        width: auto !important;
        min-width: 0 !important;
        min-height: 56px !important;
        display: flex !important;
        align-items: center !important;
      }
      .st-key-identity-row [data-testid="stColumn"]:nth-child(2) [data-testid="stVerticalBlock"],
      .st-key-identity-row [data-testid="stColumn"]:nth-child(2) [data-testid="stElementContainer"],
      .st-key-identity-row [data-testid="stColumn"]:nth-child(2) [data-testid="stMarkdown"],
      .st-key-identity-row [data-testid="stColumn"]:nth-child(2) [data-testid="stMarkdown"] > div {
        min-height: 56px !important;
        height: auto !important;
        display: flex !important;
        align-items: center !important;
      }
      .st-key-identity-row [data-testid="stColumn"]:last-child {
        flex: 0 0 auto !important;
        width: auto !important;
        min-width: max-content !important;
        min-height: 56px !important;
        display: flex !important;
        align-items: center !important;
      }
      .st-key-identity-row [data-testid="stFullScreenFrame"],
      .st-key-identity-row [data-testid="stImage"],
      .st-key-identity-row [data-testid="stImageContainer"] {
        width: 56px !important;
      }
      .st-key-identity-row [data-testid="stMarkdownContainer"],
      .st-key-identity-row [data-testid="stMarkdownContainer"] p {
        display: flex !important;
        align-items: center !important;
        gap: 0.35rem;
        margin: 0;
        color: #1d2a27;
        line-height: 1;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

from agent.hr_assistant import ask
from app.chat.avatars import assistant_avatar, avatar_for_user
from app.chat.format import format_updated_at, split_cited_display
from app.chat.identity import identity_option_label
from app.chat.preview import load_source_preview
from app.chat.tools import outline_tool_call, render_tool_outline
from kb.authz import load_users
from kb.store import init_db
from kb.worker import ingest_once

os.environ.setdefault("APP_ROOT", str(ROOT))
os.environ.setdefault("DATA_DIR", str(ROOT / "data"))
_env_file = ROOT / ".env"
if _env_file.exists():
    for _line in _env_file.read_text(encoding="utf-8").splitlines():
        _stripped = _line.strip()
        if not _stripped or _stripped.startswith("#") or "=" not in _stripped:
            continue
        _key, _value = _stripped.split("=", 1)
        _key = _key.strip()
        if _key and _key not in os.environ:
            os.environ[_key] = _value.strip().strip("'").strip('"')

init_db()
if not st.session_state.get("kb_bootstrapped"):
    ingest_once()
    st.session_state["kb_bootstrapped"] = True

st.markdown(
    """
    <div class="chat-banner">
      <strong>Assistente HR</strong><br>
      <small>Chat dipendente · le risposte citano titolo e versione</small>
    </div>
    """,
    unsafe_allow_html=True,
)

users = load_users()
user_ids = list(users)
if st.session_state.get("selected_user") not in users:
    st.session_state["selected_user"] = user_ids[0] if user_ids else ""
selected = str(st.session_state.get("selected_user") or "")
with st.container(key="identity-row"):
    identity_avatar, identity_current, identity_switch = st.columns(
        [1, 6, 2.4],
        gap="xxsmall",
        vertical_alignment="center",
    )
    with identity_avatar:
        st.image(avatar_for_user(selected), width=56)
    with identity_current:
        if selected in users:
            st.markdown(identity_option_label(users[selected]))
    with identity_switch:
        with st.popover("Cambia utente", icon=":material/switch_account:"):
            for user_id, user in users.items():
                if st.button(
                    identity_option_label(user),
                    key=f"switch-user-{user_id}",
                    width="stretch",
                    type="primary" if user_id == selected else "secondary",
                ):
                    st.session_state["selected_user"] = user_id
                    st.rerun()

if st.session_state.get("session_user") != selected:
    st.session_state["session_user"] = selected
    st.session_state["messages"] = []
    st.session_state.pop("pending_question", None)

if "messages" not in st.session_state:
    st.session_state["messages"] = []


@st.dialog("Fonte", width="large", dismissible=True)
def show_source_preview(doc_id: str, cited_version: object = None) -> None:
    preview = load_source_preview(str(st.session_state.get("session_user") or selected), doc_id)
    document = preview.get("document")
    if not document:
        st.write("Non puoi aprire questa fonte.")
        return
    updated = format_updated_at(str(document.get("updated_at") or ""))
    title = str(document.get("title") or "Documento")
    meta = f"{title} · versione {document.get('version')} · sola lettura"
    if updated:
        meta = f"{meta} · {updated}"
    st.caption(meta)
    if cited_version not in (None, "") and int(document.get("version") or 0) != int(cited_version):
        st.info("La versione corrente è diversa da quella citata nella risposta.")
    st.markdown(str(document.get("content") or ""))


for message_index, message in enumerate(st.session_state["messages"]):
    if message["role"] == "assistant":
        bubble = st.chat_message("assistant", avatar=assistant_avatar())
    else:
        bubble = st.chat_message("user", avatar=avatar_for_user(selected))
    with bubble:
        content = message["content"]
        sources = list(message.get("sources") or [])
        if message["role"] == "assistant":
            lead, quote, numbers = split_cited_display(content)
            if lead:
                st.markdown(lead)
            if quote or sources:
                with st.container(key=f"extract-{message_index}"):
                    if quote:
                        st.markdown(quote)
                    source_by_number = {
                        int(source.get("n") or index): source
                        for index, source in enumerate(sources, start=1)
                    }
                    for number in numbers or list(source_by_number):
                        source = source_by_number.get(number) or {}
                        doc_id = str(source.get("doc_id") or "")
                        if st.button(
                            f"[{number}]",
                            key=f"cite-{message_index}-{number}",
                            type="secondary",
                            icon=":material/open_in_new:",
                        ):
                            show_source_preview(doc_id, source.get("version"))
        else:
            st.markdown(content)
        if message["role"] == "assistant":
            with st.expander("Dietro le quinte", expanded=False):
                trace = message.get("tool_trace") or []
                if not trace:
                    st.write("Nessun tool chiamato per questa risposta.")
                for entry in trace:
                    st.html(render_tool_outline(outline_tool_call(entry)))

question = st.chat_input("Fai una domanda sulle policy HR")
if question:
    st.session_state["messages"].append({"role": "user", "content": question})
    st.session_state["pending_question"] = question
    st.rerun()

pending_question = st.session_state.get("pending_question")
if pending_question:
    with st.chat_message("assistant", avatar=assistant_avatar()):
        st.skeleton(height=16)
        st.skeleton(height=16)
        st.skeleton(height=16, width=220)
        try:
            result = ask(selected, pending_question)
        finally:
            st.session_state.pop("pending_question", None)
    st.session_state["messages"].append(
        {
            "role": "assistant",
            "content": result["answer"],
            "sources": result.get("sources") or [],
            "tool_trace": result.get("tool_trace") or [],
        }
    )
    st.rerun()
