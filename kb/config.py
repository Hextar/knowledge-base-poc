"""Paths and runtime settings. Secrets come only from the environment."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env(root: Path | None = None) -> None:
    base = root or ROOT
    os.environ.setdefault("APP_ROOT", str(base))
    env_file = base / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        # Do not override variables already set in the process environment.
        if key and key not in os.environ:
            os.environ[key] = value.strip().strip("'").strip('"')


def app_root() -> Path:
    raw = os.environ.get("APP_ROOT")
    if not raw:
        return ROOT
    path = Path(raw)
    if not path.is_absolute():
        path = (ROOT / path).resolve()
    return path


def data_dir() -> Path:
    raw = os.environ.get("DATA_DIR", str(ROOT / "data"))
    path = Path(raw)
    if not path.is_absolute():
        path = (ROOT / path).resolve()
    return path


def seed_dir() -> Path:
    return app_root() / "seed"


def sources_dir() -> Path:
    return data_dir() / "sources"


def policies_dir() -> Path:
    return sources_dir() / "policies"


def faq_path() -> Path:
    return sources_dir() / "faq.json"


def employees_path() -> Path:
    return sources_dir() / "employees.json"


def users_path() -> Path:
    return data_dir() / "users.yaml"


def db_path() -> Path:
    return data_dir() / "kb.db"


def lance_dir() -> Path:
    return data_dir() / "lancedb"


def originals_dir() -> Path:
    return data_dir() / "originals"


def embed_cache_dir() -> Path:
    return data_dir() / ".fastembed_cache"


def reconcile_request_path() -> Path:
    return data_dir() / "reconcile.request"


def confirm_deletes_path() -> Path:
    return data_dir() / "confirm_deletes.request"


def restore_request_path() -> Path:
    return data_dir() / "restore.request"


POLL_SECONDS = 10
RECONCILE_SECONDS = 60
EMBED_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
EMBED_DIM = 384
MASS_DELETE_RATIO = 0.5
