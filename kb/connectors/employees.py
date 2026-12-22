"""Live read of employee contracts. Values are never copied into the index."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any

from kb.config import employees_path
from kb.models import make_doc_id

SOURCE = "employees"


def load_records() -> list[dict[str, Any]]:
    path = employees_path()
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    return list(raw.get("employees") or [])


def get_record(employee_id: str) -> dict[str, Any] | None:
    for item in load_records():
        if str(item.get("id") or "") == employee_id:
            return item
    return None


def resolve_employee_ref(value: str) -> str | None:
    """Map an employee id or display name to the canonical employee id."""
    needle = (value or "").strip()
    if not needle:
        return None
    records = load_records()
    for item in records:
        employee_id = str(item.get("id") or "")
        if employee_id == needle:
            return employee_id
    lowered = needle.casefold()
    matches: list[str] = []
    for item in records:
        employee_id = str(item.get("id") or "")
        name = str(item.get("display_name") or "")
        if employee_id.casefold() == lowered or name.casefold() == lowered:
            matches.append(employee_id)
    if len(matches) == 1:
        return matches[0]
    return None


def employee_ids_in_text(text: str) -> list[str]:
    """Return employee ids whose id or display name appears as a whole word."""
    found: list[str] = []
    blob = text or ""
    for item in load_records():
        employee_id = str(item.get("id") or "")
        name = str(item.get("display_name") or "")
        tokens = [token for token in (employee_id, name) if token]
        if any(re.search(rf"\b{re.escape(token)}\b", blob, re.IGNORECASE) for token in tokens):
            if employee_id and employee_id not in found:
                found.append(employee_id)
    return found


def source_updated_at() -> str:
    path = employees_path()
    if not path.exists():
        return ""
    stamp = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).replace(microsecond=0)
    return stamp.isoformat()


def record_doc_id(employee_id: str) -> str:
    return make_doc_id(SOURCE, employee_id)


def salary_monthly(item: dict[str, Any]) -> float | None:
    salary = item.get("salary")
    if salary is None or salary == "":
        return None
    return round(float(salary) / 12, 2)


def format_record(item: dict[str, Any]) -> str:
    name = str(item.get("display_name") or item.get("id") or "")
    currency = str(item.get("salary_currency") or "")
    salary = item.get("salary")
    monthly = salary_monthly(item)
    salary_text = f"{salary} {currency}".strip()
    monthly_text = f"{monthly} {currency}".strip() if monthly is not None else ""
    return (
        f"Contratto di {name}\n\n"
        f"## Dati contrattuali\n\n"
        f"Ruolo: {item.get('role') or ''}\n"
        f"Paese: {item.get('country') or ''}\n"
        f"Regione: {item.get('region') or ''}\n"
        f"Tipo di contratto: {item.get('contract_type') or ''}\n"
        f"Data di inizio: {item.get('start_date') or ''}\n\n"
        f"## Retribuzione\n\n"
        f"Stipendio lordo annuo: {salary_text}\n"
        f"Numero di mensilità: 12\n"
        f"Stipendio lordo mensile (annuo / 12): {monthly_text}\n\n"
        f"## Ferie\n\n"
        f"Giorni di ferie annuali: {item.get('leave_entitlement')}\n"
        f"Giorni di ferie a disposizione: {item.get('leave_available')}\n"
    )
