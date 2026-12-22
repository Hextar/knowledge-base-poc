"""Copy the original mocked sources back into the live data directory."""

from __future__ import annotations

import shutil
from pathlib import Path

from kb.config import data_dir, restore_request_path, seed_dir


def _replace_policy_files(seed_folder: Path, live_folder: Path) -> None:
    live_folder.mkdir(parents=True, exist_ok=True)
    seed_names = {path.name for path in seed_folder.glob("*.md")}
    for path in live_folder.glob("*.md"):
        if path.name not in seed_names:
            path.unlink()
    for path in sorted(seed_folder.glob("*.md")):
        shutil.copy2(path, live_folder / path.name)


def restore_original_data(
    seed_root: Path | None = None,
    live_root: Path | None = None,
) -> None:
    """Rewrite live sources and users.yaml from the seed snapshot.

    Extra policy files created in a demo are removed. The worker is asked to
    catch up; this function never writes the knowledge base.
    """
    seed = seed_root or seed_dir()
    live = live_root or data_dir()
    seed_sources = seed / "sources"
    live_sources = live / "sources"
    if not (seed / "users.yaml").is_file() or not seed_sources.is_dir():
        raise FileNotFoundError(f"original mocked data is missing under {seed}")

    live.mkdir(parents=True, exist_ok=True)
    live_sources.mkdir(parents=True, exist_ok=True)
    _replace_policy_files(seed_sources / "policies", live_sources / "policies")
    shutil.copy2(seed_sources / "faq.json", live_sources / "faq.json")
    shutil.copy2(seed_sources / "employees.json", live_sources / "employees.json")
    shutil.copy2(seed / "users.yaml", live / "users.yaml")
    request = live / "restore.request" if live_root is not None else restore_request_path()
    request.write_text("1", encoding="utf-8")
