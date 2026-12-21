"""Turn a live employee record into a short answer for the asked fact."""

from __future__ import annotations

import re
from typing import Any

MONTHLY = re.compile(r"mensil|monthly|al mese|per month|/mese", re.IGNORECASE)
SALARY = re.compile(r"stipend|salary|retribuz|\bral\b|paga", re.IGNORECASE)
LEAVE_LEFT = re.compile(
    r"a disposizione|disponibil|residu|rimast|\bleft\b|remaining|available",
    re.IGNORECASE,
)
LEAVE = re.compile(r"ferie|vacation|leave|pto", re.IGNORECASE)
CONTRACT = re.compile(r"contratt|assunzion|start date|tipo di contratto", re.IGNORECASE)


def format_money(amount: float, currency: str) -> str:
    if abs(amount - round(amount)) < 0.001:
        whole = f"{int(round(amount)):,}".replace(",", ".")
        return f"{whole} {currency}".strip()
    formatted = f"{amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{formatted} {currency}".strip()


def _salary_parts(record: dict[str, Any]) -> tuple[float, str]:
    salary = float(record.get("salary") or 0)
    currency = str(record.get("salary_currency") or "").strip()
    return salary, currency


def _italian(question: str) -> bool:
    return bool(
        re.search(
            r"[àèéìòù]|qual[e']|stipendio|ferie|mensile|mio|mia|disponibil",
            question or "",
            re.IGNORECASE,
        )
    )


def focused_record_answer(question: str, record: dict[str, Any]) -> tuple[str, str]:
    """Return a direct lead sentence and a short source excerpt."""
    asked = question or ""
    italian = _italian(asked)
    salary, currency = _salary_parts(record)
    annual = format_money(salary, currency)
    monthly = format_money(salary / 12, currency)
    leave_available = record.get("leave_available")
    leave_entitlement = record.get("leave_entitlement")

    if SALARY.search(asked) and MONTHLY.search(asked):
        if italian:
            lead = (
                f"Il tuo stipendio mensile lordo è **{monthly}**, "
                f"cioè {annual} annui diviso 12."
            )
            excerpt = f"Stipendio: {annual} lordi annui."
        else:
            lead = (
                f"Your gross monthly salary is **{monthly}**, "
                f"that is {annual} a year divided by 12."
            )
            excerpt = f"Salary: {annual} gross per year."
        return lead, excerpt

    if SALARY.search(asked):
        if italian:
            lead = f"Il tuo stipendio lordo annuo è **{annual}**."
            excerpt = f"Stipendio: {annual} lordi annui."
        else:
            lead = f"Your gross annual salary is **{annual}**."
            excerpt = f"Salary: {annual} gross per year."
        return lead, excerpt

    if LEAVE_LEFT.search(asked) or (LEAVE.search(asked) and "a disposizione" in asked.lower()):
        if italian:
            lead = f"Hai **{leave_available} giorni di ferie** a disposizione."
            excerpt = f"Giorni di ferie a disposizione: {leave_available}."
        else:
            lead = f"You have **{leave_available} vacation days** available."
            excerpt = f"Vacation days available: {leave_available}."
        return lead, excerpt

    if LEAVE.search(asked):
        if italian:
            lead = (
                f"Hai **{leave_available} giorni di ferie** a disposizione, "
                f"su {leave_entitlement} giorni annuali."
            )
            excerpt = (
                f"Giorni di ferie annuali: {leave_entitlement}. "
                f"Giorni di ferie a disposizione: {leave_available}."
            )
        else:
            lead = (
                f"You have **{leave_available} vacation days** available, "
                f"out of {leave_entitlement} days a year."
            )
            excerpt = (
                f"Annual vacation days: {leave_entitlement}. "
                f"Vacation days available: {leave_available}."
            )
        return lead, excerpt

    if CONTRACT.search(asked):
        contract_type = record.get("contract_type") or ""
        start_date = record.get("start_date") or ""
        if italian:
            lead = f"Hai un contratto **{contract_type}** dal {start_date}."
            excerpt = f"Tipo di contratto: {contract_type}. Data di inizio: {start_date}."
        else:
            lead = f"You have a **{contract_type}** contract starting {start_date}."
            excerpt = f"Contract type: {contract_type}. Start date: {start_date}."
        return lead, excerpt

    if italian:
        lead = (
            f"Hai **{leave_available} giorni di ferie** a disposizione "
            f"e uno stipendio lordo di **{annual}** annui."
        )
        excerpt = (
            f"Stipendio: {annual} lordi annui. "
            f"Giorni di ferie a disposizione: {leave_available}."
        )
    else:
        lead = (
            f"You have **{leave_available} vacation days** available "
            f"and a gross annual salary of **{annual}**."
        )
        excerpt = (
            f"Salary: {annual} gross per year. "
            f"Vacation days available: {leave_available}."
        )
    return lead, excerpt


def format_focused_cited_answer(lead: str, excerpt: str, index: int = 1) -> str:
    quote = "\n".join(f"> {line}" if line.strip() else ">" for line in excerpt.splitlines())
    return f"{lead}\n\n{quote}\n>\n> [{index}]"
