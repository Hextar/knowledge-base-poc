"""Live employee contracts: remaining leave and salary, read from the source."""

from __future__ import annotations

import inspect
import json
from pathlib import Path

from kb.authz import set_session_user
from kb.store import list_documents
from kb.tools import get_document_tool, query_records, search_knowledge
from tests.employee_fixtures import EMPLOYEES, write_employees


def _record_ids(result: dict) -> list[str]:
    return [item["employee_id"] for item in result.get("records") or []]


def test_giulia_reads_her_remaining_leave_live(kb_env: Path) -> None:
    write_employees(kb_env)
    set_session_user("giulia")
    result = query_records()
    assert _record_ids(result) == ["giulia"]
    record = result["records"][0]
    assert record["leave_available"] == 12
    assert record["leave_entitlement"] == 26
    assert record["salary"] == 42000
    assert record["salary_annual"] == 42000
    assert record["salary_monthly"] == 3500
    assert record["salary_payments_per_year"] == 12
    assert "12" in record["text"]
    assert "42000" in record["text"] or "42.000" in record["text"]
    assert "3500" in record["text"] or "3.500" in record["text"]
    assert record["citation"]["doc_id"] == "employees:giulia"
    assert record["citation"]["source"] == "employees"


def test_employee_cannot_read_another_contract(kb_env: Path) -> None:
    write_employees(kb_env)
    set_session_user("giulia")
    hidden = query_records(employee_id="liam")
    assert hidden["records"] == []
    assert hidden["discarded"][0]["reason"] == "permissions"
    document = get_document_tool("employees:liam")
    assert document["document"] is None
    assert document["discarded"][0]["reason"] == "permissions"


def test_hr_can_read_every_contract(kb_env: Path) -> None:
    write_employees(kb_env)
    set_session_user("sara")
    own = query_records()
    assert _record_ids(own) == ["sara"]
    giulia = query_records(employee_id="giulia")
    assert _record_ids(giulia) == ["giulia"]
    assert giulia["records"][0]["salary"] == 42000
    liam = get_document_tool("employees:liam")
    assert liam["document"] is not None
    assert "68000" in liam["document"]["content"] or "68.000" in liam["document"]["content"]


def test_hr_can_query_another_contract_by_display_name(kb_env: Path) -> None:
    write_employees(kb_env)
    set_session_user("sara")
    giulia = query_records(employee_id="Giulia")
    assert _record_ids(giulia) == ["giulia"]
    assert giulia["records"][0]["salary"] == 42000
    assert giulia["records"][0]["citation"]["doc_id"] == "employees:giulia"


def test_employee_query_by_another_display_name_is_denied(kb_env: Path) -> None:
    write_employees(kb_env)
    set_session_user("giulia")
    hidden = query_records(employee_id="Liam")
    assert hidden["records"] == []
    assert hidden["discarded"][0]["reason"] == "permissions"


def test_live_read_sees_source_change_without_ingest(kb_env: Path) -> None:
    path = write_employees(kb_env)
    set_session_user("giulia")
    before = query_records()
    assert before["records"][0]["leave_available"] == 12

    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["employees"][0]["leave_available"] = 9
    path.write_text(json.dumps(payload), encoding="utf-8")

    after = query_records()
    assert after["records"][0]["leave_available"] == 9
    indexed = {doc["doc_id"] for doc in list_documents()}
    assert "employees:giulia" not in indexed


def test_search_does_not_index_salaries_or_remaining_leave(kb_env: Path) -> None:
    write_employees(kb_env)
    set_session_user("giulia")
    result = search_knowledge("stipendio salary ferie residue 42000 12 giorni", limit=10)
    ids = [item["citation"]["doc_id"] for item in result["results"]]
    assert all(not doc_id.startswith("employees:") for doc_id in ids)
    blob = " ".join(item.get("text") or "" for item in result["results"])
    assert "42000" not in blob
    assert "68000" not in blob


def test_query_records_fail_closed_without_identity(kb_env: Path) -> None:
    write_employees(kb_env)
    set_session_user(None)
    result = query_records()
    assert result["records"] == []
    assert result["discarded"][0]["reason"] == "permissions"


def test_query_records_never_takes_session_identity() -> None:
    params = set(inspect.signature(query_records).parameters)
    assert params.isdisjoint({"user", "user_id", "username", "identity", "groups", "region"})


def test_removing_hr_hides_other_contracts(kb_env: Path) -> None:
    write_employees(kb_env)
    users = kb_env / "users.yaml"
    text = users.read_text(encoding="utf-8").replace("    - hr\n", "")
    users.write_text(text, encoding="utf-8")
    set_session_user("sara")
    hidden = query_records(employee_id="giulia")
    assert hidden["records"] == []
    assert hidden["discarded"][0]["reason"] == "permissions"
    own = query_records()
    assert _record_ids(own) == ["sara"]


def test_fixture_covers_the_three_demo_users() -> None:
    ids = {item["id"] for item in EMPLOYEES["employees"]}
    assert ids == {"giulia", "liam", "sara"}
