"""Admin console frontend: writes only source files and users.yaml, never the KB."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
_root = str(ROOT)
# Streamlit runs this file as a script, so the project root must be first on sys.path.
if _root in sys.path:
    sys.path.remove(_root)
sys.path.insert(0, _root)

st.set_page_config(
    page_title="Console delle fonti",
    page_icon="🗂️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      .stApp { background: #14181f; }
      h1, h2, h3 { color: #f3c969; font-family: "IBM Plex Sans", sans-serif; letter-spacing: 0.02em; }
      .admin-banner {
        background: #1e2530;
        border-left: 6px solid #f3c969;
        color: #e8edf2;
        padding: 0.9rem 1.1rem;
        margin-bottom: 1rem;
      }
      .admin-banner small { color: #9aa7b5; }
      [data-testid="stDataFrame"] { border: 1px solid #2c3644; }
      header[data-testid="stHeader"] { display: none; }
      .stApp { padding-top: 0; }
      .stMainBlockContainer { padding: 1rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

from app.identity import country_label
from app.console.restore import restore_original_data
from app.console.status import source_status_label
from app.console.users_admin import known_groups, save_user_groups, users_table
from kb.config import (
    confirm_deletes_path,
    employees_path,
    faq_path,
    policies_dir,
    reconcile_request_path,
    users_path,
)
from kb.store import list_events, source_state

os.environ.setdefault("DATA_DIR", str(ROOT / "data"))
os.environ.setdefault("APP_ROOT", str(ROOT))
restore_nonce = int(st.session_state.get("restore_nonce", 0))

st.markdown(
    """
    <div class="admin-banner">
      <strong>Console delle fonti</strong><br>
      <small>Admin · simula SharePoint, il portale FAQ, i contratti HR e Okta. Non scrive nella knowledge base.</small>
    </div>
    """,
    unsafe_allow_html=True,
)

def render_indexed_source_status(name: str) -> None:
    state = source_state(name)
    st.markdown(source_status_label(name, state["paused"]))
    if state["paused"] and state["pause_reason"]:
        st.caption(state["pause_reason"])


def render_employees_status() -> None:
    st.markdown("employees")
    st.caption("Lettura in tempo reale dalla fonte, senza copia nell'indice.")


tab_fonti, tab_groups, tab_events, tab_status = st.tabs(
    ["FONTI", "GRUPPO UTENTI", "REGISTRO EVENTI", "STATO DELLE FONTI"]
)

with tab_fonti:
    tab_policies, tab_faq, tab_employees = st.tabs(["Policy", "FAQ", "Contratti"])

    with tab_policies:
        render_indexed_source_status("policies")
        folder = policies_dir()
        folder.mkdir(parents=True, exist_ok=True)
        files = sorted(path.name for path in folder.glob("*.md"))
        selected = st.selectbox(
            "Documento",
            options=["(nuovo)"] + files,
            key=f"policy_select_{restore_nonce}",
        )
        if selected == "(nuovo)":
            filename = st.text_input(
                "Nome file",
                value="nuova-policy.md",
                key=f"policy_filename_{restore_nonce}",
            )
            content = st.text_area(
                "Markdown",
                height=320,
                value="---\nid: nuova-policy\ntitle: Nuova policy\nscope: general\nregion: ALL\ngroups:\n  - employees\n---\n\n# Nuova policy\n",
                key=f"policy_markdown_new_{restore_nonce}",
            )
        else:
            filename = selected
            content = st.text_area(
                "Markdown",
                height=320,
                value=(folder / selected).read_text(encoding="utf-8"),
                key=f"policy_markdown_{selected}_{restore_nonce}",
            )
        col_save, col_delete = st.columns(2)
        if col_save.button("Salva policy", type="primary"):
            # The worker polls this folder; the console never writes the index.
            (folder / filename).write_text(content, encoding="utf-8")
            st.success(f"Scritto {filename} nella cartella delle policy.")
        if selected != "(nuovo)" and col_delete.button("Cancella policy"):
            (folder / selected).unlink()
            st.warning(f"Cancellato {selected}. Il riconciliatore toglierà il documento dalla KB.")

    with tab_faq:
        render_indexed_source_status("faq")
        path = faq_path()
        raw = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"faqs": []}
        edited = st.data_editor(
            raw.get("faqs") or [],
            num_rows="dynamic",
            width="stretch",
            key=f"faq_editor_{restore_nonce}",
        )
        if st.button("Salva FAQ", type="primary"):
            path.write_text(json.dumps({"faqs": edited}, ensure_ascii=False, indent=2), encoding="utf-8")
            st.success("File FAQ aggiornato.")

    with tab_employees:
        render_employees_status()
        path = employees_path()
        raw = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"employees": []}
        edited = st.data_editor(
            raw.get("employees") or [],
            num_rows="dynamic",
            width="stretch",
            key=f"employees_editor_{restore_nonce}",
        )
        st.caption("Lettura in tempo reale: stipendio e ferie residue non passano dall'indice.")
        if st.button("Salva contratti", type="primary"):
            path.write_text(
                json.dumps({"employees": edited}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            st.success("File contratti aggiornato. La chat legge i valori dalla fonte.")

with tab_groups:
    users_file = users_path()
    rows = users_table(users_file)
    for row in rows:
        row["paese"] = country_label(str(row.get("paese") or ""))
    edited = st.data_editor(
        rows,
        hide_index=True,
        num_rows="fixed",
        disabled=["id", "nome", "paese"],
        column_config={
            "id": st.column_config.TextColumn("Utente"),
            "nome": st.column_config.TextColumn("Nome"),
            "paese": st.column_config.TextColumn("Paese"),
            "gruppi": st.column_config.MultiselectColumn(
                "Gruppi",
                options=known_groups(users_file),
                accept_new_options=True,
                help="Aggiungi o togli gruppi. Il cambio ha effetto subito.",
            ),
        },
        key=f"users_groups_editor_{restore_nonce}",
        width="stretch",
    )
    if st.button("Salva gruppi", type="primary"):
        save_user_groups(users_file, edited)
        st.success("users.yaml aggiornato. Il cambio di gruppo ha effetto subito.")

with tab_events:
    st.dataframe(list_events(), width="stretch", height=520)

with tab_status:
    for name in ("policies", "faq"):
        render_indexed_source_status(name)
    render_employees_status()
    if st.button("Esegui riconciliazione"):
        # The worker watches this file and reconciles on the next cycle.
        reconcile_request_path().write_text("1", encoding="utf-8")
        st.info("Richiesta di riconciliazione inviata al worker.")
    if st.button("Conferma cancellazione di massa"):
        confirm_deletes_path().write_text("1", encoding="utf-8")
        st.warning("Conferma inviata: il worker potrà applicare i tombstone.")
    st.divider()
    st.caption(
        "Riporta policy, FAQ, contratti e gruppi ai dati originali del POC. "
        "Il worker riallinea la knowledge base al ciclo successivo."
    )
    if st.session_state.pop("restore_done", False):
        st.success("Dati originali ripristinati. Il worker sta riallineando la knowledge base.")
    confirm_restore = st.checkbox("Confermo il ripristino dei dati originali")
    if st.button("Ripristina dati originali", disabled=not confirm_restore):
        restore_original_data()
        st.session_state["restore_nonce"] = restore_nonce + 1
        st.session_state["restore_done"] = True
        st.rerun()
