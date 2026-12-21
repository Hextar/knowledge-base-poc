"""LLM answer evaluation: ground truth, similarity, and the 0.9 mean gate."""

from __future__ import annotations

import json
from pathlib import Path

from eval.answers import normalize_answer
from eval.llm_eval import (
    evaluate_runs,
    evaluate_runs_async,
    format_progress_line,
    format_summary,
    load_golden_cases,
    mean_score,
    passes_threshold,
    write_eval_log,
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


def test_q07_ground_truth_says_the_document_exists_but_is_hidden() -> None:
    cases = {case["id"]: case for case in load_golden_cases(GOLDEN)}
    answer = cases["q07"]["ground_truth_answer"]
    assert cases["q07"]["user"] == "giulia"
    assert cases["q07"]["must_include"] == []
    assert "policies:fasce-retributive" in cases["q07"]["must_exclude"]
    assert "esiste" in answer
    assert "permessi" in answer
    assert "32.000" not in answer


def test_default_threshold_is_0_7() -> None:
    from eval.llm_eval import DEFAULT_THRESHOLD

    assert DEFAULT_THRESHOLD == 0.7
    assert passes_threshold(0.7) is True
    assert passes_threshold(0.69) is False


def test_q05_ground_truth_is_the_canada_vacation_policy() -> None:
    cases = {case["id"]: case for case in load_golden_cases(GOLDEN)}
    answer = cases["q05"]["ground_truth_answer"]
    assert cases["q05"]["user"] == "liam"
    assert cases["q05"]["query"] == "How many vacation days do I have in Canada?"
    assert cases["q05"]["must_include"] == ["policies:ferie-canada"]
    assert "15" in answer
    assert "statutory" in answer.lower()


def test_normalize_answer_strips_citations_and_markdown() -> None:
    raw = (
        "Puoi fare **3 giorni** di smart working a settimana. [1]\n\n"
        "> I dipendenti in Italia possono lavorare in smart working fino a 3 giorni.\n"
        ">\n"
        "> [1]"
    )
    cleaned = normalize_answer(raw)
    assert cleaned == "Puoi fare 3 giorni di smart working a settimana."
    assert "[1]" not in cleaned
    assert ">" not in cleaned
    assert "**" not in cleaned
    assert "I dipendenti in Italia" not in cleaned


def test_normalize_answer_drops_the_source_block() -> None:
    raw = (
        "Puoi fare fino a **3 giorni di smart working a settimana** [1].\n\n"
        "---\n\n"
        "**Fonti**\n\n"
        "> [1] **Policy smart working Italia** · v1 · 2026-12-21\n"
        "> \"I dipendenti in Italia possono lavorare in smart working fino a 3 giorni.\"\n"
        "> `policies:smart-working-italia`"
    )
    cleaned = normalize_answer(raw)
    assert cleaned == "Puoi fare fino a 3 giorni di smart working a settimana."
    assert "---" not in cleaned
    assert "Fonti" not in cleaned
    assert "Policy smart working Italia" not in cleaned
    assert "policies:smart-working-italia" not in cleaned
    assert "2026-12-21" not in cleaned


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
                "In Italia puoi fare fino a 3 giorni di smart working a settimana. [1]\n\n"
                "---\n\n"
                "> [1] Policy smart working Italia · v1 · 2026-12-21\n"
                "> `policies:smart-working-italia`"
            )
        }

    report = evaluate_runs(cases, ask=fake_ask, runs=2)
    assert report["runs_per_question"] == 2
    assert len(report["results"]) == 2
    assert "policies:smart-working-italia" not in report["results"][0]["normalized_answer"]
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


def test_progress_line_colors_pass_and_fail_like_a_test_run() -> None:
    passing = {
        "case_id": "q01",
        "run": 1,
        "query": "Quanti giorni?",
        "score": 0.95,
    }
    failing = {
        "case_id": "q04",
        "run": 2,
        "query": "Quanti giorni di ferie ho in Italia?",
        "score": 0.78,
    }
    ok = format_progress_line(
        passing, runs=2, done=1, total=4, threshold=0.9, color=True
    )
    bad = format_progress_line(
        failing, runs=2, done=2, total=4, threshold=0.9, color=True
    )
    assert "PASSED" in ok
    assert "\033[32;1mPASSED\033[0m" in ok
    assert "q01" in ok
    assert "FAILED" in bad
    assert "\033[31;1mFAILED\033[0m" in bad
    assert "q04" in bad
    assert "0.7800" in bad
    plain = format_progress_line(
        failing, runs=2, done=2, total=4, threshold=0.9, color=False
    )
    assert "FAILED" in plain
    assert "\033[" not in plain


def test_summary_lists_weak_answers_and_the_mean_gate() -> None:
    report = {
        "threshold": 0.9,
        "mean_score": 0.84,
        "passed": False,
        "results": [
            {"case_id": "q01", "run": 1, "query": "ok", "score": 0.95},
            {"case_id": "q04", "run": 1, "query": "ferie", "score": 0.73},
        ],
    }
    text = format_summary(report, color=False)
    assert "1 failed, 1 passed" in text
    assert "q04" in text
    assert "ferie" in text
    assert "q01" not in text
    assert "0.8400" in text
    assert text.strip().endswith("FAILED")


def test_summary_says_passed_when_the_mean_clears_the_threshold() -> None:
    report = {
        "threshold": 0.9,
        "mean_score": 0.91,
        "passed": True,
        "results": [
            {"case_id": "q01", "run": 1, "query": "ok", "score": 0.91},
        ],
    }
    text = format_summary(report, color=False)
    assert "1 passed" in text
    assert "failed" not in text
    assert text.strip().endswith("PASSED")


def test_write_eval_log_uses_a_timestamp_under_the_output_dir(tmp_path: Path) -> None:
    from datetime import datetime

    report = {"passed": True, "mean_score": 1.0, "results": []}
    moment = datetime(2026, 12, 21, 23, 36, 12)
    path = write_eval_log(report, tmp_path, moment=moment)
    assert path.parent == tmp_path
    assert path.name == "eval_2026-12-21T233612"
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["mean_score"] == 1.0
    second = write_eval_log(report, tmp_path, moment=moment)
    assert second != path
    assert second.name.startswith("eval_2026-12-21T233612")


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
