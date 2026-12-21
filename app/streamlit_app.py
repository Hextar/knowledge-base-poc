"""Deprecated combined entrypoint. Use the two frontends instead."""

import streamlit as st

st.set_page_config(page_title="HR Knowledge Base POC")
st.title("Due frontend")
st.write("Avvia la chat e la console come processi separati:")
st.code(
    "uv run streamlit run app/chat.py --server.port 8501\n"
    "uv run streamlit run app/console.py --server.port 8502"
)
