# LLM answer evaluation

This folder measures two different things:

1. **Retrieval** (`tests/test_golden.py`): `golden_set.json` still lists `must_include` and `must_exclude`. Search must recall the right documents and must not leak forbidden ones.
2. **LLM answers** (`eval/llm_eval.py`): the assistant answers each golden question several times from the knowledge base. Each answer is compared with `ground_truth_answer`. The overall mean similarity must be at least **0.7**.

## Golden set

Eval reads a frozen corpus in `eval/data/`: the same sources and `users.yaml` the golden answers were written from. The admin console writes only `data/`, so smoke-testing the platform cannot change retrieval or LLM scores.

`eval/golden_set.json` is the shared question list. Every case has:

- `id`, `user`, `query`
- `must_include`, `must_exclude` for retrieval checks
- `ground_truth_answer`: the expected factual answer, written from the knowledge-base sources

Question `q05` is the Canada vacation policy: 15 days a year, plus statutory holidays. The question names Canada, the same way `q04` names Italy, so the answer is the policy entitlement. Remaining days are a different question and come from the live contract. Question `q07` is a permission case: the salary-band document exists, but Giulia cannot read it. The ground truth says it is not visible with her permissions and does not include the reserved figures.

## How the LLM score is computed

1. Ingest `eval/data/`, not the live console corpus in `data/`.
2. For each golden question, call `agent.hr_assistant.ask_async` **10 times** by default, with the case user as the session identity. Up to **4** answers are in flight at once (`--concurrency`). The whole run shares one event loop, and the Anthropic client is closed after each answer. Scoring stays on that loop, and the JSON report is ordered by question, then run.
3. Strip the citation block, quote lines, and Markdown from the answer. `normalized_answer` keeps the reply, not the sources.
4. Embed the cleaned answer and the ground truth with the same local model used by search (`paraphrase-multilingual-MiniLM-L12-v2`).
5. Score that pair with cosine similarity, clipped to `[0, 1]`.
6. Average **every question and every run**. Pass if that overall mean is `>= 0.7`.

The gate is the overall mean. A single weak question can still pass if the rest of the set stays high enough.

`ANTHROPIC_API_KEY` is required. Without it the assistant falls back to quoted search hits, which is not an LLM evaluation.

## Run it

```bash
uv run python -m eval.llm_eval
uv run python -m eval.llm_eval --runs 10 --threshold 0.7
uv run python -m eval.llm_eval --limit 2 --runs 2
uv run python -m eval.llm_eval --concurrency 1
uv run python -m eval.llm_eval --log
```

Each answer prints a colored `PASSED` or `FAILED` line on stderr, using the same threshold as the gate. A summary at the end repeats the weak answers, the counts, and whether the **mean** passed. Color follows the terminal and turns off when `NO_COLOR` is set.

`--log` writes the full JSON report to `eval/.output/eval_<timestamp>`. The command exits `0` on pass, `1` if the mean is below the threshold, and `2` if the API key is missing.

Unit tests for scoring live in `tests/test_llm_eval.py` and do not call the model. The full repeated LLM run is a separate command because it is slow and uses the API.

## Passing run

A passing run of `uv run python -m eval.llm_eval --runs 2 --log`. One answer can fail the per-question threshold while the overall mean still passes:

![Terminal showing a passing LLM evaluation run](../docs/screenshots/llm_eval.jpg)
