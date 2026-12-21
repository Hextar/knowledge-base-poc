"""Live read of employee contracts. Values are never copied into the index."""

from __future__ import annotations

import json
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
