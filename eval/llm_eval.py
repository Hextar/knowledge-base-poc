"""Ask the HR assistant repeatedly and score answers against the golden set."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from eval.answers import normalize_answer
from eval.similarity import answer_similarity

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = Path(__file__).resolve().parent / "golden_set.json"
EVAL_DATA = Path(__file__).resolve().parent / "data"
EVAL_OUTPUT = Path(__file__).resolve().parent / ".output"
DEFAULT_RUNS = 10
DEFAULT_THRESHOLD = 0.70
DEFAULT_CONCURRENCY = 4
_SUMMARY_WIDTH = 80

AskFn = Callable[[str, str], dict[str, Any]]
AsyncAskFn = Callable[[str, str], Awaitable[dict[str, Any]]]


def load_golden_cases(path: Path = GOLDEN) -> list[dict[str, Any]]:
    cases = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(cases, list) or not cases:
        raise ValueError(f"golden set is empty: {path}")
    for case in cases:
        if not str(case.get("ground_truth_answer") or "").strip():
            raise ValueError(f"{case.get('id')} is missing ground_truth_answer")
    return cases


def mean_score(results: list[dict[str, Any]]) -> float:
    if not results:
        return 0.0
    return sum(float(item["score"]) for item in results) / len(results)


def passes_threshold(score: float, threshold: float = DEFAULT_THRESHOLD) -> bool:
    return score >= threshold


def use_color(stream: Any | None = None) -> bool:
    if os.environ.get("NO_COLOR") is not None:
        return False
    target = sys.stderr if stream is None else stream
    isatty = getattr(target, "isatty", None)
    return bool(isatty and isatty())


def _paint(text: str, code: str, *, color: bool) -> str:
    if not color:
        return text
    return f"\033[{code}m{text}\033[0m"


def format_progress_line(
    item: dict[str, Any],
    *,
    runs: int,
    done: int,
    total: int,
    threshold: float,
    color: bool,
) -> str:
    passed = passes_threshold(float(item["score"]), threshold)
    status = _paint("PASSED" if passed else "FAILED", "32;1" if passed else "31;1", color=color)
    percent = f"[{done / total * 100:5.1f}%]" if total else "[  0.0%]"
    query = str(item.get("query") or "")
    return (
        f"{item['case_id']} run {item['run']}/{runs} {status} {float(item['score']):.4f}  "
        f"{query}  {_paint(percent, '2', color=color)}"
    )


def format_summary(report: dict[str, Any], *, color: bool) -> str:
    threshold = float(report["threshold"])
    results = list(report["results"])
    failed = [
        item for item in results if not passes_threshold(float(item["score"]), threshold)
    ]
    passed_count = len(results) - len(failed)
    lines: list[str] = []
    for item in failed:
        lines.append(
            f"{_paint('FAILED', '31;1', color=color)} {item['case_id']} "
            f"run {item['run']}  {float(item['score']):.4f}  {item['query']}"
        )
    if failed and passed_count:
        count = f"{len(failed)} failed, {passed_count} passed"
    elif failed:
        count = f"{len(failed)} failed"
    else:
        count = f"{passed_count} passed"
    gate_passed = bool(report["passed"])
    gate_code = "32;1" if gate_passed else "31;1"
    label = f" {count} "
    pad = max(1, (_SUMMARY_WIDTH - len(label)) // 2)
    banner = f"{'=' * pad}{label}{'=' * (_SUMMARY_WIDTH - pad - len(label))}"
    lines.append(_paint(banner, gate_code, color=color))
    lines.append(f"mean {float(report['mean_score']):.4f}  threshold {threshold:.4f}")
    lines.append(_paint("PASSED" if gate_passed else "FAILED", gate_code, color=color))
    return "\n".join(lines)


def eval_log_path(directory: Path, moment: datetime) -> Path:
    stamp = moment.strftime("%Y-%m-%dT%H%M%S")
    candidate = directory / f"eval_{stamp}"
    if not candidate.exists():
        return candidate
    index = 2
    while (directory / f"eval_{stamp}-{index}").exists():
        index += 1
    return directory / f"eval_{stamp}-{index}"


def write_eval_log(
    report: dict[str, Any],
    directory: Path = EVAL_OUTPUT,
    moment: datetime | None = None,
) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = eval_log_path(directory, moment or datetime.now())
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def _score_result(
    case: dict[str, Any],
    run: int,
    payload: dict[str, Any],
) -> dict[str, Any]:
    answer = str(payload.get("answer") or "")
    score = answer_similarity(answer, str(case["ground_truth_answer"]))
    return {
        "case_id": case["id"],
        "user": case["user"],
        "query": case["query"],
        "run": run,
        "answer": answer,
        "normalized_answer": normalize_answer(answer),
        "ground_truth_answer": case["ground_truth_answer"],
        "score": round(score, 4),
    }


def _report(
    cases: list[dict[str, Any]],
    results: list[dict[str, Any]],
    runs: int,
    threshold: float,
) -> dict[str, Any]:
    overall = mean_score(results)
    return {
        "runs_per_question": runs,
        "questions": len(cases),
        "answers": len(results),
        "threshold": threshold,
        "mean_score": round(overall, 4),
        "passed": passes_threshold(overall, threshold),
        "results": results,
    }


def evaluate_runs(
    cases: list[dict[str, Any]],
    ask: AskFn,
    runs: int = DEFAULT_RUNS,
    threshold: float = DEFAULT_THRESHOLD,
) -> dict[str, Any]:
    if runs < 1:
        raise ValueError("runs must be at least 1")
    results: list[dict[str, Any]] = []
    for case in cases:
        for run in range(1, runs + 1):
            payload = ask(str(case["user"]), str(case["query"]))
            results.append(_score_result(case, run, payload))
    return _report(cases, results, runs, threshold)


async def evaluate_runs_async(
    cases: list[dict[str, Any]],
    ask: AsyncAskFn,
    runs: int = DEFAULT_RUNS,
    threshold: float = DEFAULT_THRESHOLD,
    concurrency: int = DEFAULT_CONCURRENCY,
) -> dict[str, Any]:
    if runs < 1:
        raise ValueError("runs must be at least 1")
    if concurrency < 1:
        raise ValueError("concurrency must be at least 1")
    semaphore = asyncio.Semaphore(concurrency)
    total = len(cases) * runs
    done = 0

    async def _one(
        case_index: int, case: dict[str, Any], run: int
    ) -> tuple[int, int, dict[str, Any]]:
        nonlocal done
        async with semaphore:
            payload = await ask(str(case["user"]), str(case["query"]))
        item = _score_result(case, run, payload)
        done += 1
        print(
            format_progress_line(
                item,
                runs=runs,
                done=done,
                total=total,
                threshold=threshold,
                color=use_color(),
            ),
            file=sys.stderr,
        )
        return case_index, run, item

    completed = await asyncio.gather(
        *[
            _one(case_index, case, run)
            for case_index, case in enumerate(cases)
            for run in range(1, runs + 1)
        ]
    )
    completed.sort(key=lambda row: (row[0], row[1]))
    results = [item for _, _, item in completed]
    return _report(cases, results, runs, threshold)


def eval_data_dir() -> Path:
    return EVAL_DATA


def use_eval_data() -> Path:
    path = eval_data_dir()
    os.environ["DATA_DIR"] = str(path)
    os.environ.setdefault("APP_ROOT", str(ROOT))
    return path


def _load_env() -> None:
    os.environ.setdefault("APP_ROOT", str(ROOT))
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            key = key.strip()
            if key and key not in os.environ:
                os.environ[key] = value.strip().strip("'").strip('"')
    use_eval_data()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Score repeated LLM answers against eval/golden_set.json."
    )
    parser.add_argument("--runs", type=int, default=DEFAULT_RUNS)
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    parser.add_argument(
        "--concurrency",
        type=int,
        default=DEFAULT_CONCURRENCY,
        help="How many answers to request at once. 1 runs one question at a time.",
    )
    parser.add_argument("--golden", type=Path, default=GOLDEN)
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Evaluate only the first N questions. 0 means all.",
    )
    parser.add_argument(
        "--log",
        action="store_true",
        help="Write the JSON report to eval/.output/eval_<timestamp>.",
    )
    args = parser.parse_args(argv)

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    _load_env()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is required to evaluate the LLM.", file=sys.stderr)
        return 2

    from agent.hr_assistant import ask_async
    from kb.store import init_db
    from kb.worker import ingest_once

    init_db()
    ingest_once()
    cases = load_golden_cases(args.golden)
    if args.limit:
        cases = cases[: args.limit]
    report = asyncio.run(
        evaluate_runs_async(
            cases,
            ask=ask_async,
            runs=args.runs,
            threshold=args.threshold,
            concurrency=args.concurrency,
        )
    )
    if args.log:
        log_path = write_eval_log(report, EVAL_OUTPUT)
        print(f"log written to {log_path}", file=sys.stderr)
    print(format_summary(report, color=use_color()), file=sys.stderr)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
