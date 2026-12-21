"""Eval and journey tests read a frozen corpus the console cannot rewrite."""

from __future__ import annotations

import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
EVAL_DATA = ROOT / "eval" / "data"
LIVE_DATA = ROOT / "data"
CONSOLE = ROOT / "app" / "console" / "app.py"
COMPOSE = ROOT / "docker-compose.yml"
LLM_EVAL = ROOT / "eval" / "llm_eval.py"
CONFTEST = ROOT / "tests" / "conftest.py"


def test_eval_data_holds_the_canonical_sources_and_users() -> None:
    policy = (
        EVAL_DATA / "sources" / "policies" / "smart-working-italia.md"
    ).read_text(encoding="utf-8")
    users = yaml.safe_load((EVAL_DATA / "users.yaml").read_text(encoding="utf-8"))
    employees = (EVAL_DATA / "sources" / "employees.json").read_text(encoding="utf-8")

    assert "3 giorni a settimana" in policy
    assert "4 giorni a settimana" not in policy
    assert set(users["users"]) >= {"giulia", "liam", "sara"}
    assert "hr" in users["users"]["sara"]["groups"]
    assert "hr" not in users["users"]["giulia"]["groups"]
    assert '"salary": 42000' in employees
    assert (EVAL_DATA / "sources" / "faq.json").is_file()


def test_llm_eval_points_at_eval_data_even_when_live_data_dir_is_set() -> None:
    from eval.llm_eval import eval_data_dir, use_eval_data

    assert eval_data_dir() == EVAL_DATA
    source = LLM_EVAL.read_text(encoding="utf-8")
    assert "use_eval_data" in source
    assert 'ROOT / "data"' not in source

    previous = os.environ.get("DATA_DIR")
    try:
        os.environ["DATA_DIR"] = str(LIVE_DATA)
        use_eval_data()
        assert Path(os.environ["DATA_DIR"]) == EVAL_DATA
    finally:
        if previous is None:
            os.environ.pop("DATA_DIR", None)
        else:
            os.environ["DATA_DIR"] = previous


def test_console_and_compose_write_only_the_live_data_dir() -> None:
    console = CONSOLE.read_text(encoding="utf-8")
    compose = COMPOSE.read_text(encoding="utf-8")

    assert 'ROOT / "data"' in console
    assert "eval/data" not in console
    assert "./data:/app/data" in compose
    assert "eval/data" not in compose


def test_pytest_seeds_journeys_from_eval_data() -> None:
    source = CONFTEST.read_text(encoding="utf-8")
    assert 'ROOT / "eval" / "data"' in source
    assert 'ROOT / "data"' not in source
