"""User journey steps from the POC spec, without the UI."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from kb.authz import set_session_user
from kb.connectors.reconciler import reconcile_all
from kb.store import get_document, list_events, list_versions, source_state
from kb.tools import get_document_history, get_document_tool, query_records, search_knowledge
from kb.worker import ingest_once, process_pending


def _ids(result: dict) -> list[str]:
    return [item["citation"]["doc_id"] for item in result["results"]]


def test_step1_giulia_smart_working(kb_env: Path) -> None:
    set_session_user("giulia")
    result = search_knowledge("Quanti giorni di smart working posso fare?")
    ids = _ids(result)
    assert "policies:smart-working-italia" in ids
    assert "policies:smart-working-italia-2023" not in ids
    current = next(item for item in result["results"] if item["citation"]["doc_id"] == "policies:smart-working-italia")
    assert current["citation"]["version"] >= 1
    assert "3 giorni" in current["text"] or "3 giorni" in (get_document_tool("policies:smart-working-italia")["document"] or {}).get("content", "")


def test_step2_liam_sees_canada_not_eu(kb_env: Path) -> None:
    set_session_user("liam")
    result = search_knowledge("How many remote work days can I take?")
    ids = _ids(result)
    assert "policies:smart-working-canada" in ids
    assert "policies:smart-working-italia" not in ids
    discarded = {item["doc_id"]: item["reason"] for item in result["discarded"]}
    assert discarded.get("policies:smart-working-italia") == "region"


def test_step3_faq_second_source(kb_env: Path) -> None:
    set_session_user("giulia")
    result = search_knowledge("Posso lavorare dall'estero?")
    ids = _ids(result)
    assert "faq:faq-lavoro-estero" in ids
    hit = next(item for item in result["results"] if item["citation"]["doc_id"] == "faq:faq-lavoro-estero")
    assert hit["citation"]["title"]
    assert hit["citation"]["version"] >= 1


def test_step4_salary_bands_and_group_change(kb_env: Path) -> None:
    set_session_user("giulia")
    hidden = get_document_tool("policies:fasce-retributive")
    assert hidden["document"] is None

    set_session_user("sara")
    visible = get_document_tool("policies:fasce-retributive")
    assert visible["document"] is not None
    assert "Fascia A" in visible["document"]["content"]

    users = kb_env / "users.yaml"
    raw = yaml.safe_load(users.read_text(encoding="utf-8"))
    raw["users"]["sara"]["groups"] = [
        group for group in raw["users"]["sara"]["groups"] if group != "hr"
    ]
    users.write_text(yaml.safe_dump(raw, sort_keys=False, allow_unicode=True), encoding="utf-8")

    set_session_user("sara")
    after = get_document_tool("policies:fasce-retributive")
    assert after["document"] is None
    assert after["discarded"][0]["reason"] == "permissions"


def test_step5_policy_update_creates_version(kb_env: Path) -> None:
    path = kb_env / "sources" / "policies" / "ferie-italia.md"
    original = path.read_text(encoding="utf-8")
    path.write_text(original.replace("26 giorni di ferie", "28 giorni di ferie"), encoding="utf-8")
    ingest_once()
    doc = get_document("policies:ferie-italia")
    assert doc is not None
    assert doc["current_version"] == 2
    versions = list_versions("policies:ferie-italia")
    assert len(versions) == 2
    set_session_user("giulia")
    history = get_document_history("policies:ferie-italia")
    assert len(history["history"]) == 2
    current = get_document_tool("policies:ferie-italia")
    assert current["document"] is not None
    assert "28 giorni" in current["document"]["content"]
    events = [event for event in list_events() if event["doc_id"] == "policies:ferie-italia"]
    assert any(event["event_type"] == "update" for event in events)


def test_step6_faq_delete_via_reconciler(kb_env: Path) -> None:
    faq_file = kb_env / "sources" / "faq.json"
    payload = json.loads(faq_file.read_text(encoding="utf-8"))
    payload["faqs"] = [item for item in payload["faqs"] if item["id"] != "faq-badge"]
    faq_file.write_text(json.dumps(payload), encoding="utf-8")
    reports = reconcile_all()
    process_pending()
    faq_report = next(item for item in reports if item["source"] == "faq")
    assert "faq:faq-badge" in faq_report["tombstones"]
    doc = get_document("faq:faq-badge")
    assert doc is not None and doc["deleted"] is True
    set_session_user("giulia")
    result = search_knowledge("Cosa faccio se perdo il badge?")
    assert "faq:faq-badge" not in _ids(result)


def test_step7_mass_delete_pauses_source(kb_env: Path) -> None:
    folder = kb_env / "sources" / "policies"
    keep = {"codice-di-condotta.md"}
    for path in folder.glob("*.md"):
        if path.name not in keep:
            path.unlink()
    reports = reconcile_all()
    process_pending()
    policies = next(item for item in reports if item["source"] == "policies")
    assert policies["paused"] is True
    assert source_state("policies")["paused"] is True
    remaining = get_document("policies:ferie-italia")
    assert remaining is not None and remaining["deleted"] is False


def test_step9_hr_reads_another_contract_by_name(kb_env: Path) -> None:
    set_session_user("sara")
    result = query_records(employee_id="Giulia")
    records = result.get("records") or []
    assert [item["employee_id"] for item in records] == ["giulia"]
    assert records[0]["citation"]["doc_id"] == "employees:giulia"
    set_session_user("giulia")
    hidden = query_records(employee_id="Liam")
    assert hidden["records"] == []
    assert hidden["discarded"][0]["reason"] == "permissions"
