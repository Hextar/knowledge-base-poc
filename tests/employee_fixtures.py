"""Test-only employee records. The author writes data/sources/employees.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

EMPLOYEES: dict[str, Any] = {
    "employees": [
        {
            "id": "giulia",
            "display_name": "Giulia",
            "role": "dipendente",
            "country": "IT",
            "region": "EU",
            "contract_type": "indeterminato",
            "start_date": "2022-03-01",
            "salary": 42000,
            "salary_currency": "EUR",
            "leave_entitlement": 26,
            "leave_available": 12,
        },
        {
            "id": "liam",
            "display_name": "Liam",
            "role": "dipendente",
            "country": "CA",
            "region": "CA",
            "contract_type": "permanent",
            "start_date": "2021-09-15",
            "salary": 68000,
            "salary_currency": "CAD",
            "leave_entitlement": 15,
            "leave_available": 8,
        },
        {
            "id": "sara",
            "display_name": "Sara",
            "role": "hr",
            "country": "IT",
            "region": "EU",
            "contract_type": "indeterminato",
            "start_date": "2019-01-10",
            "salary": 55000,
            "salary_currency": "EUR",
            "leave_entitlement": 26,
            "leave_available": 18,
        },
    ]
}


def write_employees(data_dir: Path, payload: dict[str, Any] | None = None) -> Path:
    path = data_dir / "sources" / "employees.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload or EMPLOYEES, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path
