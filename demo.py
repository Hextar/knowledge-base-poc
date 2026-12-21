"""Run the demo journey from the terminal."""

from __future__ import annotations

import json
from pathlib import Path

from kb.authz import set_session_user
from kb.config import data_dir
from kb.connectors.reconciler import reconcile_all
from kb.store import get_document, init_db, list_versions
from kb.tools import get_document_history, get_document_tool, search_knowledge
from kb.worker import ingest_once, process_pending


def show(title: str) -> None:
    print(f"\n=== {title} ===")


def main() -> None:
    init_db()
    ingest_once()

    show("1. Giulia chiede lo smart working")
    set_session_user("giulia")
    print(json.dumps(search_knowledge("Quanti giorni di smart working posso fare?"), ensure_ascii=False, indent=2))

    show("2. Liam fa la stessa domanda")
    set_session_user("liam")
    print(json.dumps(search_knowledge("How many remote work days can I take?"), ensure_ascii=False, indent=2))

    show("3. Giulia chiede se può lavorare dall'estero")
    set_session_user("giulia")
    print(json.dumps(search_knowledge("Posso lavorare dall'estero?"), ensure_ascii=False, indent=2))

    show("4. Fasce retributive: Giulia no, Sara sì, poi Sara esce da hr")
    set_session_user("giulia")
    print("Giulia", get_document_tool("policies:fasce-retributive"))
    set_session_user("sara")
    print("Sara", get_document_tool("policies:fasce-retributive")["document"]["title"])
    users = data_dir() / "users.yaml"
    original_users = users.read_text(encoding="utf-8")
    users.write_text(original_users.replace("      - hr\n", ""), encoding="utf-8")
    print("Sara dopo", get_document_tool("policies:fasce-retributive"))
    users.write_text(original_users, encoding="utf-8")

    show("5. Modifica ferie Italia")
    path = data_dir() / "sources" / "policies" / "ferie-italia.md"
    original = path.read_text(encoding="utf-8")
    path.write_text(original.replace("26 giorni di ferie", "28 giorni di ferie"), encoding="utf-8")
    ingest_once()
    set_session_user("giulia")
    print(get_document_tool("policies:ferie-italia")["document"]["content"])
    print(get_document_history("policies:ferie-italia"))
    path.write_text(original, encoding="utf-8")
    ingest_once()

    show("6. Cancella FAQ badge e riconcilia")
    faq_file = data_dir() / "sources" / "faq.json"
    original_faq = faq_file.read_text(encoding="utf-8")
    payload = json.loads(original_faq)
    payload["faqs"] = [item for item in payload["faqs"] if item["id"] != "faq-badge"]
    faq_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(reconcile_all())
    process_pending()
    print("deleted", get_document("faq:faq-badge"))
    faq_file.write_text(original_faq, encoding="utf-8")
    ingest_once()

    show("7. Cancellazione di massa: la fonte va in pausa")
    folder = data_dir() / "sources" / "policies"
    saved = {path.name: path.read_text(encoding="utf-8") for path in folder.glob("*.md")}
    for path in folder.glob("*.md"):
        if path.name != "codice-di-condotta.md":
            path.unlink()
    print(reconcile_all())
    print("ferie ancora presenti", get_document("policies:ferie-italia"))
    for name, text in saved.items():
        (folder / name).write_text(text, encoding="utf-8")
    from kb.store import set_source_paused

    set_source_paused("policies", False, "")
    ingest_once()
    print("versioni ferie", list_versions("policies:ferie-italia"))


if __name__ == "__main__":
    main()
