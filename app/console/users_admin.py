"""Read and write Okta-like groups in users.yaml. Never touches the KB."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


def _load(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"users": {}}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {"users": {}}


def _normalize_groups(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        items = [part.strip() for part in value.split(",")]
    else:
        items = [str(part).strip() for part in value]
    seen: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.append(item)
    return seen


def users_table(path: Path) -> list[dict[str, Any]]:
    raw = _load(path)
    rows: list[dict[str, Any]] = []
    for user_id, item in (raw.get("users") or {}).items():
        rows.append(
            {
                "id": user_id,
                "nome": str(item.get("display_name") or user_id),
                "paese": str(item.get("country") or ""),
                "gruppi": _normalize_groups(item.get("groups")),
            }
        )
    return rows


def known_groups(path: Path) -> list[str]:
    groups = {"employees", "hr"}
    for row in users_table(path):
        groups.update(row["gruppi"])
    return sorted(groups)


def save_user_groups(path: Path, rows: list[dict[str, Any]]) -> None:
    # Only groups change. Identity fields stay as they are in users.yaml.
    raw = _load(path)
    users = raw.setdefault("users", {})
    for row in rows:
        user_id = str(row.get("id") or "")
        if user_id not in users:
            continue
        users[user_id]["groups"] = _normalize_groups(row.get("gruppi"))
    path.write_text(yaml.safe_dump(raw, sort_keys=False, allow_unicode=True), encoding="utf-8")
