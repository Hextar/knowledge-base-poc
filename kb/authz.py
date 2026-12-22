"""Identity, groups, and fail-closed permission checks."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

import yaml

from kb.config import users_path

_SESSION_USER_ID: str | None = None


@dataclass(frozen=True)
class User:
    user_id: str
    display_name: str
    role: str
    country: str
    region: str
    groups: tuple[str, ...]


def load_users() -> dict[str, User]:
    path = users_path()
    if not path.exists():
        return {}
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    users: dict[str, User] = {}
    for user_id, item in (raw.get("users") or {}).items():
        users[user_id] = User(
            user_id=user_id,
            display_name=str(item.get("display_name") or user_id),
            role=str(item.get("role") or ""),
            country=str(item.get("country") or ""),
            region=str(item.get("region") or ""),
            groups=tuple(item.get("groups") or []),
        )
    return users


def set_session_user(user_id: str | None) -> None:
    # Identity is process-local: the MCP server sets it once at start.
    global _SESSION_USER_ID
    _SESSION_USER_ID = user_id


def session_user_id() -> str | None:
    return _SESSION_USER_ID


def current_user() -> User | None:
    if not _SESSION_USER_ID:
        return None
    return load_users().get(_SESSION_USER_ID)


def _today() -> str:
    return date.today().isoformat()


def denial_reason(user: User | None, record: dict[str, Any], today: str | None = None) -> str | None:
    """Return why the record is hidden, or None if the user may see it.

    Fail closed: missing identity, missing groups, or a failed check denies access.
    """
    if user is None:
        return "permissions"
    if record.get("deleted"):
        return "deleted"
    groups = record.get("groups") or []
    if not groups or not set(user.groups).intersection(groups):
        return "permissions"
    region = record.get("region") or ""
    if region not in ("ALL", user.region):
        return "region"
    day = today or _today()
    valid_from = record.get("valid_from") or ""
    valid_to = record.get("valid_to") or ""
    if valid_from and valid_from > day:
        return "validity"
    if valid_to and valid_to < day:
        return "validity"
    return None


def can_access(user: User | None, record: dict[str, Any], today: str | None = None) -> bool:
    return denial_reason(user, record, today) is None


def final_check(user: User | None, record: dict[str, Any], today: str | None = None) -> bool:
    """Last gate before a result is returned. Any error denies access."""
    try:
        return can_access(user, record, today)
    except Exception:
        return False


def history_denial_reason(user: User | None, record: dict[str, Any], today: str | None = None) -> str | None:
    """History stays visible after expiry. Groups, region, start date, and deletion still apply."""
    visible = dict(record)
    deleted = bool(visible.get("deleted"))
    visible["deleted"] = False
    visible["valid_to"] = ""
    reason = denial_reason(user, visible, today)
    if reason:
        return reason
    if deleted:
        return "deleted"
    return None


def history_final_check(user: User | None, record: dict[str, Any], today: str | None = None) -> bool:
    try:
        return history_denial_reason(user, record, today) is None
    except Exception:
        return False


def employee_denial_reason(user: User | None, employee_id: str) -> str | None:
    """Own contract, or any contract for HR. Missing identity fails closed."""
    if user is None or not employee_id:
        return "permissions"
    if user.user_id == employee_id:
        return None
    if "hr" in user.groups:
        return None
    return "permissions"


def employee_final_check(user: User | None, employee_id: str) -> bool:
    try:
        return employee_denial_reason(user, employee_id) is None
    except Exception:
        return False
