"""Requirement 5.5: the session identity shows country as a flag and groups as chips."""

from __future__ import annotations

from pathlib import Path

from kb.authz import User

ROOT = Path(__file__).resolve().parent.parent
CHAT = ROOT / "app" / "chat" / "app.py"

GIULIA = User("giulia", "Giulia", "dipendente", "IT", "EU", ("employees",))
LIAM = User("liam", "Liam", "dipendente", "CA", "CA", ("employees",))
SARA = User("sara", "Sara", "hr", "IT", "EU", ("employees", "hr"))


def test_italy_and_canada_render_as_flag_emoji() -> None:
    from app.chat.identity import country_flag

    assert country_flag("IT") == "🇮🇹"
    assert country_flag("CA") == "🇨🇦"
    assert country_flag("it") == "🇮🇹"


def test_unknown_country_falls_back_to_the_code() -> None:
    from app.chat.identity import country_flag

    assert country_flag("") == ""
    assert country_flag("Italy") == "Italy"


def test_country_label_uses_the_chat_flag_with_code_and_name() -> None:
    from app.chat.identity import country_label

    assert country_label("IT") == "🇮🇹 IT, Italia"
    assert country_label("CA") == "🇨🇦 CA, Canada"
    assert country_label("it") == "🇮🇹 IT, Italia"
    assert country_label("") == ""
    assert country_label("Italy") == "Italy"


def test_identity_label_uses_a_flag_and_permission_chips() -> None:
    from app.chat.identity import identity_option_label

    giulia = identity_option_label(GIULIA)
    liam = identity_option_label(LIAM)
    sara = identity_option_label(SARA)

    assert giulia.startswith("Giulia")
    assert "🇮🇹" in giulia
    assert "🇨🇦" in liam
    assert ":gray-badge[employees]" in giulia
    assert ":gray-badge[employees]" in liam
    assert ":orange-badge[hr]" in sara
    assert "(IT, employees)" not in giulia
    assert "IT" not in giulia
    assert "CA" not in liam


def test_chat_frontend_shows_only_the_current_user() -> None:
    source = CHAT.read_text(encoding="utf-8")
    assert "identity_option_label" in source
    assert "st.pills" not in source
    assert "user.country, {', '.join(user.groups)}" not in source


def test_chat_frontend_switches_user_from_a_dropdown() -> None:
    source = CHAT.read_text(encoding="utf-8")
    assert "st.popover" in source
    assert "Cambia utente" in source
    assert "switch-user-" in source
