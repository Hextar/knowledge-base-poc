"""Requirement 5.3: describe_capabilities lists sources and tools, not permissions."""

from __future__ import annotations

import json
from pathlib import Path

from kb.authz import set_session_user
from kb.tools import describe_capabilities


def test_describe_capabilities_hides_groups_and_other_users(kb_env: Path) -> None:
    set_session_user("sara")
    payload = describe_capabilities()
    dumped = json.dumps(payload)

    assert "sources" in payload
    assert "tools" in payload
    assert "known_users" not in payload
    assert "groups" not in payload
    user = payload.get("user")
    if isinstance(user, dict):
        assert "groups" not in user
        assert "region" not in user
    assert "giulia" not in dumped
    assert "liam" not in dumped
    assert '"hr"' not in dumped
