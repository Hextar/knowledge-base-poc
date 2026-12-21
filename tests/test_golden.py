from __future__ import annotations

import json
from pathlib import Path

from kb.authz import set_session_user
from kb.tools import search_knowledge

GOLDEN = Path(__file__).resolve().parent.parent / "eval" / "golden_set.json"


def test_golden_recall_at_5(kb_env: Path) -> None:
    cases = json.loads(GOLDEN.read_text(encoding="utf-8"))
    hits = 0
    needed = 0
    failures: list[str] = []
    for case in cases:
        set_session_user(case["user"])
        result = search_knowledge(case["query"], limit=5)
        ids = [item["citation"]["doc_id"] for item in result["results"]]
        for doc_id in case["must_include"]:
            needed += 1
            if doc_id in ids:
                hits += 1
            else:
                failures.append(f"{case['id']} missing {doc_id} in {ids}")
        for doc_id in case["must_exclude"]:
            assert doc_id not in ids, f"{case['id']} leaked {doc_id}"
    recall = hits / needed if needed else 1.0
    assert recall >= 0.90, f"recall@5={recall:.2f}; " + "; ".join(failures)
