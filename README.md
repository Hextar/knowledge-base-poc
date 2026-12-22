# HR knowledge base POC

Proof of concept: an HR chatbot that answers from a permissioned knowledge base. Three fake sources feed the assistant. Markdown policies and a JSON FAQ export are ingested into one canonical model, searched through MCP tools, and kept up to date by polling and a reconciler. Employee contracts live in `data/sources/employees.json` and are read live: salary and remaining leave are never copied into the index.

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

## Screenshots

Chat as Giulia, asking `Quanti giorni di smart posso fare?`:

![Chat as Giulia asking how many smart-working days she can take](docs/screenshots/chat.png)

Admin console, with the Italian smart-working policy open:

![Admin console showing policies, FAQ, and employee contracts](docs/screenshots/console.png)

## Local development

```bash
uv sync
uv run pytest
uv run python -m eval.llm_eval
uv run python -m kb.worker
uv run streamlit run app/chat/app.py --server.port 8501
uv run streamlit run app/console/app.py --server.port 8502
```

The worker polls every 10 seconds and reconciles every minute. In the console, **Esegui riconciliazione** avoids waiting during a demo. After edits, deletes, or group changes, restore the original mocked data as described in [`docs/RESTORE.md`](docs/RESTORE.md).

## Docs

- [`docs/POC_ASSUMPTIONS.md`](docs/POC_ASSUMPTIONS.md): assumptions that bound this POC against the broader knowledge-base architecture, and what those limits still prove
- [`docs/USER_JOURNEY.md`](docs/USER_JOURNEY.md): step-by-step test of the running chat and console
- [`docs/RESTORE.md`](docs/RESTORE.md): how to put the original mocked sources and users back after a demo
- [`eval/EVAL.md`](eval/EVAL.md): how repeated LLM answers are scored against ground truth

## Layout

- `data/sources/` and `data/users.yaml`: live fake company systems; the console writes here
- `seed/`: original mocked sources and users; the console restore copies this snapshot back onto the live files
- `data/sources/policies/`: Markdown HR policies
- `data/sources/faq.json`: JSON FAQ export
- `data/sources/employees.json`: live HR contracts (`id`, role, country, region, contract type, start date, salary, leave entitlement, leave available). The author writes this file.
- `eval/data/`: frozen copy of the sources and users used by the golden set, journey tests, and LLM evaluation. The console cannot update it.
- `kb/connectors/`: polling connectors and reconciler
- `kb/pipeline/`: canonical transform, chunking, embeddings, publication
- `kb/store.py`, `kb/search.py`, `kb/authz.py`: SQLite, LanceDB, permissions
- `kb/mcp_server.py`: search tools plus live `query_records`
- `agent/hr_assistant.py`: assistant
- `app/chat/`: employee chat frontend on port 8501
- `app/console/`: admin source console on port 8502
- `docs/POC_ASSUMPTIONS.md`: assumptions that limit the POC while still testing the architecture
- `docs/USER_JOURNEY.md`: manual test of the running chat and console
- `docs/RESTORE.md`: restore of the original mocked sources and users
- `eval/` and `tests/`: golden set, frozen eval corpus, LLM answer evaluation ([`eval/EVAL.md`](eval/EVAL.md)), and journey checks
