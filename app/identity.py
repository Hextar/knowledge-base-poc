"""Shared identity labels: country flags and group chips."""

from __future__ import annotations

from kb.authz import User

GROUP_BADGE_COLORS = {
    "employees": "gray",
    "hr": "orange",
}

COUNTRY_NAMES = {
    "IT": "Italia",
    "CA": "Canada",
}


def country_flag(country: str) -> str:
    code = (country or "").strip()
    if len(code) != 2 or not code.isalpha():
        return code
    upper = code.upper()
    # Regional indicator symbols: A maps to 🇦, B to 🇧, and so on.
    return "".join(chr(0x1F1E6 + ord(char) - ord("A")) for char in upper)


def country_label(country: str) -> str:
    code = (country or "").strip()
    if not code:
        return ""
    flag = country_flag(code)
    if len(code) != 2 or not code.isalpha():
        return code
    upper = code.upper()
    name = COUNTRY_NAMES.get(upper)
    if name:
        return f"{flag} {upper}, {name}"
    return f"{flag} {upper}"


def permission_chip(group: str) -> str:
    color = GROUP_BADGE_COLORS.get(group, "blue")
    return f":{color}-badge[{group}]"


def identity_option_label(user: User) -> str:
    parts = [user.display_name]
    flag = country_flag(user.country)
    if flag:
        parts.append(flag)
    chips = " ".join(permission_chip(group) for group in user.groups)
    if chips:
        parts.append(chips)
    return " ".join(parts)
