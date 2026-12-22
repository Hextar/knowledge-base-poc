from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from kb.authz import set_session_user
from kb.store import init_db
from kb.worker import ingest_once

ROOT = Path(__file__).resolve().parent.parent
SEED = ROOT / "eval" / "data"


@pytest.fixture()
def kb_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # Copy the frozen eval corpus so tests never touch live console data.
    data = tmp_path / "data"
    shutil.copytree(SEED / "sources", data / "sources")
    shutil.copy(SEED / "users.yaml", data / "users.yaml")
    monkeypatch.setenv("DATA_DIR", str(data))
    monkeypatch.setenv("APP_ROOT", str(ROOT))
    os.environ["DATA_DIR"] = str(data)
    init_db()
    ingest_once()
    yield data
    set_session_user(None)
