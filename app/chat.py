"""Employee chat frontend: session identity, cited answers, per-message tools."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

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
      [data-testid="stChatMessage"] blockquote {
        margin: 0.85rem 0 0.4rem;
        padding: 0.75rem 0.95rem;
        border-left: 4px solid #1d4a42;
        background: #f3efe4;
        border-radius: 0 12px 12px 0;
        color: #31443f;
      }
      [data-testid="stChatMessage"] blockquote p {
        margin: 0;
        font-family: Georgia, serif;
        font-size: 0.98rem;
      }
      .source-list { margin-top: 0.9rem; }
      .source-heading {
        font-family: Georgia, serif;
        font-weight: 700;
        color: #1d4a42;
        margin-bottom: 0.45rem;
      }
      .source-card {
        display: flex;
        gap: 0.7rem;
        align-items: flex-start;
        background: #f7f1e6;
        border: 1px solid #e4d8c4;
        border-radius: 12px;
        padding: 0.55rem 0.75rem;
        margin-bottom: 0.4rem;
      }
      .source-index {
        color: #1d4a42;
        font-weight: 700;
        min-width: 1.6rem;
      }
      .source-meta {
        color: #5d6d68;
        font-size: 0.86rem;
        margin-top: 0.1rem;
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
from app.chat_avatars import assistant_avatar, avatar_for_user
from app.chat_format import render_source_cards
from app.chat_identity import identity_option_label
from app.chat_tools import outline_tool_call, render_tool_outline
from kb.authz import load_users
from kb.store import init_db
from kb.worker import ingest_once

os.environ.setdefault("APP_ROOT", str(ROOT))
os.environ.setdefault("DATA_DIR", str(ROOT / "data"))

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

for message in st.session_state["messages"]:
    if message["role"] == "assistant":
        bubble = st.chat_message("assistant", avatar=assistant_avatar())
    else:
        bubble = st.chat_message("user", avatar=avatar_for_user(selected))
    with bubble:
        st.markdown(message["content"])
        if message.get("sources"):
            st.html(render_source_cards(message["sources"]))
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
