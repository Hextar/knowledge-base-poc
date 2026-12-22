"""Restore the original mocked sources after console edits, deletes, and group changes."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import yaml

from kb.authz import load_users, set_session_user
from kb.config import restore_request_path
from kb.connectors.reconciler import reconcile_all
from kb.store import get_document, source_state
from kb.tools import get_document_tool, search_knowledge
from kb.worker import process_pending, run_cycle

ROOT = Path(__file__).resolve().parent.parent
SEED = ROOT / "seed"
CONSOLE = ROOT / "app" / "console" / "app.py"
DOCKERFILE = ROOT / "Dockerfile"
RESTORE = ROOT / "app" / "console" / "restore.py"


def _snapshot_live(live: Path, seed: Path) -> None:
    shutil.copytree(live / "sources", seed / "sources")
    shutil.copy(live / "users.yaml", seed / "users.yaml")


def test_seed_holds_the_original_live_mocked_corpus() -> None:
    ferie = (SEED / "sources" / "policies" / "ferie-italia.md").read_text(encoding="utf-8")
    users = yaml.safe_load((SEED / "users.yaml").read_text(encoding="utf-8"))
    employees = (SEED / "sources" / "employees.json").read_text(encoding="utf-8")
    policies = sorted(path.name for path in (SEED / "sources" / "policies").glob("*.md"))

    assert "26 giorni di ferie" in ferie
    assert "28 giorni di ferie" not in ferie
    assert "hr" in users["users"]["sara"]["groups"]
    assert '"salary": 45000' in employees
    assert (SEED / "sources" / "faq.json").is_file()
    assert "ferie-italia.md" in policies
    assert len(policies) == 9


def test_restore_rewrites_live_sources_and_users_from_seed(tmp_path: Path) -> None:
    from app.console.restore import restore_original_data

    seed = tmp_path / "seed"
    live = tmp_path / "data"
    seed_policies = seed / "sources" / "policies"
    live_policies = live / "sources" / "policies"
    seed_policies.mkdir(parents=True)
    live_policies.mkdir(parents=True)
    (seed / "sources" / "faq.json").write_text('{"faqs": [{"id": "faq-badge"}]}', encoding="utf-8")
    (seed / "sources" / "employees.json").write_text(
        '{"employees": [{"id": "giulia", "leave_available": 12}]}',
        encoding="utf-8",
    )
    (seed / "users.yaml").write_text("users:\n  sara:\n    groups: [employees, hr]\n", encoding="utf-8")
    (seed_policies / "ferie-italia.md").write_text("26 giorni di ferie", encoding="utf-8")

    (live / "sources" / "faq.json").write_text('{"faqs": []}', encoding="utf-8")
    (live / "sources" / "employees.json").write_text(
        '{"employees": [{"id": "giulia", "leave_available": 9}]}',
        encoding="utf-8",
    )
    (live / "users.yaml").write_text("users:\n  sara:\n    groups: [employees]\n", encoding="utf-8")
    (live_policies / "ferie-italia.md").write_text("28 giorni di ferie", encoding="utf-8")
    (live_policies / "nuova-policy.md").write_text("demo extra", encoding="utf-8")

    restore_original_data(seed_root=seed, live_root=live)

    assert (live_policies / "ferie-italia.md").read_text(encoding="utf-8") == "26 giorni di ferie"
    assert not (live_policies / "nuova-policy.md").exists()
    assert json.loads((live / "sources" / "faq.json").read_text(encoding="utf-8"))["faqs"][0]["id"] == "faq-badge"
    employees = json.loads((live / "sources" / "employees.json").read_text(encoding="utf-8"))
    assert employees["employees"][0]["leave_available"] == 12
    users = yaml.safe_load((live / "users.yaml").read_text(encoding="utf-8"))
    assert users["users"]["sara"]["groups"] == ["employees", "hr"]
    assert (live / "restore.request").is_file()


def test_restore_module_never_writes_the_knowledge_base() -> None:
    source = RESTORE.read_text(encoding="utf-8")
    forbidden = [
        "kb.db",
        "lancedb",
        "publish_event",
        "set_source_paused",
        "init_db",
        "eval/data",
        "eval / \"data\"",
    ]
    for name in forbidden:
        assert name not in source, f"restore writes the KB or eval corpus through {name}"


def test_console_offers_restore_of_original_mocked_data() -> None:
    source = CONSOLE.read_text(encoding="utf-8")
    assert "Ripristina dati originali" in source
    assert "restore_original_data" in source
    assert "eval/data" not in source
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")
    assert "COPY seed ./seed" in dockerfile


def test_restore_then_worker_republishes_edited_and_deleted_documents(kb_env: Path, tmp_path: Path) -> None:
    from app.console.restore import restore_original_data

    seed = tmp_path / "seed"
    _snapshot_live(kb_env, seed)

    ferie = kb_env / "sources" / "policies" / "ferie-italia.md"
    ferie.write_text(
        ferie.read_text(encoding="utf-8").replace("26 giorni di ferie", "28 giorni di ferie"),
        encoding="utf-8",
    )
    faq_file = kb_env / "sources" / "faq.json"
    payload = json.loads(faq_file.read_text(encoding="utf-8"))
    payload["faqs"] = [item for item in payload["faqs"] if item["id"] != "faq-badge"]
    faq_file.write_text(json.dumps(payload), encoding="utf-8")
    users = kb_env / "users.yaml"
    raw = yaml.safe_load(users.read_text(encoding="utf-8"))
    raw["users"]["sara"]["groups"] = ["employees"]
    users.write_text(yaml.safe_dump(raw, sort_keys=False, allow_unicode=True), encoding="utf-8")
    run_cycle(last_reconcile=0.0)
    reconcile_all()
    process_pending()

    restore_original_data(seed_root=seed, live_root=kb_env)
    assert restore_request_path().is_file()
    run_cycle(last_reconcile=0.0)

    set_session_user("giulia")
    ferie_doc = get_document_tool("policies:ferie-italia")
    assert ferie_doc["document"] is not None
    assert "26 giorni" in ferie_doc["document"]["content"]
    badge = search_knowledge("Cosa faccio se perdo il badge?")
    ids = [item["citation"]["doc_id"] for item in badge["results"]]
    assert "faq:faq-badge" in ids
    assert load_users()["sara"].groups == ("employees", "hr")
    assert not restore_request_path().exists()


def test_restore_unpauses_a_source_after_a_mass_delete(kb_env: Path, tmp_path: Path) -> None:
    from app.console.restore import restore_original_data

    seed = tmp_path / "seed"
    _snapshot_live(kb_env, seed)
    folder = kb_env / "sources" / "policies"
    for path in folder.glob("*.md"):
        if path.name != "codice-di-condotta.md":
            path.unlink()
    reports = reconcile_all()
    process_pending()
    policies = next(item for item in reports if item["source"] == "policies")
    assert policies["paused"] is True
    remaining = get_document("policies:ferie-italia")
    assert remaining is not None and remaining["deleted"] is False

    restore_original_data(seed_root=seed, live_root=kb_env)
    run_cycle(last_reconcile=0.0)

    assert source_state("policies")["paused"] is False
    restored = get_document("policies:ferie-italia")
    assert restored is not None and restored["deleted"] is False
    set_session_user("giulia")
    current = get_document_tool("policies:ferie-italia")
    assert current["document"] is not None
    assert "26 giorni" in current["document"]["content"]
