"""Secrets come from the environment; .env fills only missing keys."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kb.config import load_env


def test_load_env_reads_missing_keys_and_keeps_existing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "ANTHROPIC_MODEL=from-file\nEXISTING=from-file\n# comment\nEMPTY\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)
    monkeypatch.setenv("EXISTING", "already-set")
    monkeypatch.delenv("APP_ROOT", raising=False)

    load_env(tmp_path)

    assert os.environ["ANTHROPIC_MODEL"] == "from-file"
    assert os.environ["EXISTING"] == "already-set"
    assert os.environ["APP_ROOT"] == str(tmp_path)
