"""LLM answer evaluation: ground truth, similarity, and the 0.9 mean gate."""

from __future__ import annotations

import json
from pathlib import Path

from eval.answers import normalize_answer
from eval.llm_eval import (
    evaluate_runs,
    evaluate_runs_async,
    load_golden_cases,
    mean_score,
    passes_threshold,
)
from eval.similarity import answer_similarity

GOLDEN = Path(__file__).resolve().parent.parent / "eval" / "golden_set.json"


def test_golden_set_keeps_retrieval_fields_and_adds_ground_truth() -> None:
    cases = json.loads(GOLDEN.read_text(encoding="utf-8"))
    assert cases
    for case in cases:
        assert case["id"]
        assert case["user"]
        assert case["query"]
        assert "must_include" in case
        assert "must_exclude" in case
        assert str(case["ground_truth_answer"]).strip()


def test_load_golden_cases_reads_ground_truth() -> None:
    cases = load_golden_cases(GOLDEN)
    first = cases[0]
    assert first["id"] == "q01"
    assert "3 giorni" in first["ground_truth_answer"]


def test_normalize_answer_strips_citations_and_markdown() -> None:
    raw = (
        "Puoi fare **3 giorni** di smart working a settimana. [1]\n\n"
        "> I dipendenti in Italia possono lavorare in smart working fino a 3 giorni.\n"
        ">\n"
        "> [1]"
    )
    cleaned = normalize_answer(raw)
    assert "3 giorni" in cleaned
    assert "[1]" not in cleaned
    assert ">" not in cleaned
    assert "**" not in cleaned


def test_identical_answers_score_near_one() -> None:
    text = "In Italia puoi fare fino a 3 giorni di smart working a settimana."
    assert answer_similarity(text, text) >= 0.99


def test_unrelated_answers_score_below_threshold() -> None:
    score = answer_similarity(
        "In Italia puoi fare fino a 3 giorni di smart working a settimana.",
        "La busta paga è disponibile sul portale HR entro il 27 di ogni mese.",
    )
    assert score < 0.90


def test_mean_score_averages_every_question_and_run() -> None:
    runs = [
        {"case_id": "q01", "run": 1, "score": 1.0},
        {"case_id": "q01", "run": 2, "score": 0.8},
        {"case_id": "q02", "run": 1, "score": 0.9},
        {"case_id": "q02", "run": 2, "score": 0.9},
    ]
    assert mean_score(runs) == 0.9


def test_overall_mean_of_at_least_0_9_passes() -> None:
    assert passes_threshold(0.90, threshold=0.90) is True
    assert passes_threshold(0.91, threshold=0.90) is True
    assert passes_threshold(0.89, threshold=0.90) is False


def test_evaluate_runs_compares_each_answer_to_ground_truth() -> None:
    cases = [
        {
            "id": "q01",
            "user": "giulia",
            "query": "Quanti giorni di smart working posso fare?",
            "ground_truth_answer": "In Italia puoi fare fino a 3 giorni di smart working a settimana.",
        }
    ]

    def fake_ask(user_id: str, question: str) -> dict[str, str]:
        assert user_id == "giulia"
        assert "smart working" in question
        return {
            "answer": (
                "Puoi lavorare in smart working fino a 3 giorni a settimana. [1]\n\n"
                "> I dipendenti in Italia possono lavorare in smart working fino a 3 giorni.\n"
                "> [1]"
            )
        }

    report = evaluate_runs(cases, ask=fake_ask, runs=2)
    assert report["runs_per_question"] == 2
    assert len(report["results"]) == 2
    assert report["mean_score"] >= 0.90
    assert report["passed"] is True
    assert all(item["case_id"] == "q01" for item in report["results"])


def test_evaluate_runs_async_uses_one_awaitable_ask() -> None:
    import asyncio

    cases = [
        {
            "id": "q01",
            "user": "giulia",
            "query": "Quanti giorni di smart working posso fare?",
            "ground_truth_answer": "In Italia puoi fare fino a 3 giorni di smart working a settimana.",
        }
    ]
    calls = {"count": 0}

    async def fake_ask(user_id: str, question: str) -> dict[str, str]:
        calls["count"] += 1
        return {"answer": "In Italia puoi fare fino a 3 giorni di smart working a settimana."}

    report = asyncio.run(evaluate_runs_async(cases, ask=fake_ask, runs=3))
    assert calls["count"] == 3
    assert report["mean_score"] >= 0.90
    assert report["passed"] is True


def test_evaluate_runs_async_overlaps_asks_and_keeps_question_order() -> None:
    import asyncio

    cases = [
        {
            "id": "q01",
            "user": "giulia",
            "query": "prima",
            "ground_truth_answer": "risposta uno",
        },
        {
            "id": "q02",
            "user": "liam",
            "query": "seconda",
            "ground_truth_answer": "risposta due",
        },
    ]
    in_flight = 0
    peak = 0

    async def fake_ask(user_id: str, question: str) -> dict[str, str]:
        nonlocal in_flight, peak
        in_flight += 1
        peak = max(peak, in_flight)
        await asyncio.sleep(0.05)
        in_flight -= 1
        answer = "risposta uno" if user_id == "giulia" else "risposta due"
        return {"answer": answer}

    report = asyncio.run(evaluate_runs_async(cases, ask=fake_ask, runs=2, concurrency=2))
    assert peak == 2
    assert [(item["case_id"], item["run"]) for item in report["results"]] == [
        ("q01", 1),
        ("q01", 2),
        ("q02", 1),
        ("q02", 2),
    ]
    assert report["answers"] == 4


def test_evaluate_runs_async_rejects_concurrency_below_one() -> None:
    import asyncio

    async def fake_ask(user_id: str, question: str) -> dict[str, str]:
        return {"answer": "unused"}

    try:
        asyncio.run(evaluate_runs_async([], ask=fake_ask, runs=1, concurrency=0))
    except ValueError as exc:
        assert "concurrency" in str(exc)
    else:
        raise AssertionError("concurrency below 1 must fail")
