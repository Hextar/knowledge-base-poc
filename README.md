# HR knowledge base POC

Proof of concept: an HR chatbot that answers from a permissioned knowledge base. Two fake sources (Markdown policies and a JSON FAQ export) are ingested into one canonical model, searched through MCP tools, and kept up to date by polling and a reconciler. Employee contracts live in `data/sources/employees.json` and are read live: salary and remaining leave are never copied into the index.

## What it shows

- Distributed sources become the same canonical document.
- Personal contract values (salary, remaining leave) are read live from the HR source.
- Chunks carry scope, region, validity, version, and groups.
- Agents use four MCP tools; identity is fixed by the session.
- Permissions and region are checked before search and again on every result.
- Adds, updates, and deletes propagate without writing to the index by hand.
- A golden set measures recall, citations, and leaks.
- Repeated LLM answers are scored against ground truth in [`eval/EVAL.md`](eval/EVAL.md).

## Start from a clean machine

```bash
cp .env.example .env
# optional: put ANTHROPIC_API_KEY in .env for the Claude assistant
docker compose up --build
```

Open the chat at http://localhost:8501 and the admin console at http://localhost:8502.

Without an API key the chat still answers from MCP search results and citations.

## Local development

```bash
uv sync
uv run pytest
uv run python -m eval.llm_eval
uv run python -m kb.worker
uv run streamlit run app/chat/app.py --server.port 8501
uv run streamlit run app/console/app.py --server.port 8502
```

The worker polls every 10 seconds and reconciles every minute. In the console, **Esegui riconciliazione** avoids waiting during a demo.

## Demo path

1. Chat as Giulia: smart working days → Italian policy, current version.
2. Chat as Liam: same question → Canada policy; EU documents excluded by region.
3. Chat as Giulia: working from abroad → FAQ, cited like a policy.
4. Salary bands: Giulia cannot see them, Sara can; remove Sara from `hr` and she cannot.
5. Console: edit the Italian leave policy → version 2, chat changes, history shows two versions.
6. Console: delete a FAQ and run reconciliation → tombstone, FAQ disappears.
7. Console: delete almost every policy → the source pauses and documents stay until confirmed.
8. Chat as Giulia: remaining leave days → live contract record, not another employee's balance.
9. Chat as Sara: another employee's salary → visible to HR; Giulia cannot see it.

## Layout

- `data/sources/` and `data/users.yaml`: fake company systems
- `data/sources/employees.json`: live HR contracts (`id`, role, country, region, contract type, start date, salary, leave entitlement, leave available). The author writes this file.
- `kb/connectors/`: polling connectors and reconciler
- `kb/pipeline/`: canonical transform, chunking, embeddings, publication
- `kb/store.py`, `kb/search.py`, `kb/authz.py`: SQLite, LanceDB, permissions
- `kb/mcp_server.py`: search tools plus live `query_records`
- `agent/hr_assistant.py`: assistant
- `app/chat/`: employee chat frontend on port 8501
- `app/console/`: admin source console on port 8502
- `eval/` and `tests/`: golden set, LLM answer evaluation ([`eval/EVAL.md`](eval/EVAL.md)), and journey checks
