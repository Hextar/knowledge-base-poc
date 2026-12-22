# POC assumptions

This proof of concept is a reduced HR assistant over the knowledge-base architecture in the system design. The design targets a global company, many source types, regional data planes, and production scale. The POC keeps the ideas that decide whether that architecture can work, and replaces every production component with the smallest equivalent that still shows the same behaviour.

It is not meant to show that the system holds 20 million documents. It is meant to show that the main design choices can be implemented and checked: different sources become one canonical model, agents use one access layer, permissions are enforced at request time, and adds, updates, and deletes propagate without anyone writing to the index.

The use case is a reduced form of phase 1 in the design: an HR chatbot. A person asks about company policies, HR FAQs, and their own contract. The assistant answers from tools and cites sources. That slice already contains country-specific policies, reserved documents, superseded versions, and documents that change or disappear.

## What the POC is meant to prove

Each property below is a claim from the design. The POC implements a small, observable version of it.

| Design claim | What the POC shows |
| --- | --- |
| Sources differ in format, access, and owner | Three fake sources: Markdown policies, a JSON FAQ export, and a JSON employee-contract file. Policies and FAQs each have a connector into the same canonical document. Contracts are read live and never indexed. |
| Data becomes knowledge an agent can use | Canonical document, section chunks with a context header, and metadata for scope, region, validity, version, and groups. Conflicting documents follow the design’s automatic rule. |
| Agents share one access layer | One MCP server. Tools keep the design names and return citations, version, and freshness. The source of a hit does not change the tool. |
| Knowledge is authorized at request time | Groups and region are filtered before search and checked again on every result. Identity is fixed by the session and is never a tool argument. A group change applies on the next question, without a reindex. |
| Knowledge stays current without manual index work | Polling picks up adds and edits. The reconciler tombstones documents that disappeared without an event. A mass delete pauses the source instead of wiping it. |
| Values that must be exact are read from the source | Remaining leave and salary come from `employees.json` through `query_records`. A contract edit is visible immediately. Those figures never enter the search index. |
| Quality is measured | A golden set checks recall, citations, and leaks. Repeated LLM answers are scored against ground truth. |

The walkthrough of these properties is in [`USER_JOURNEY.md`](USER_JOURNEY.md). How answers are scored is in [`../eval/EVAL.md`](../eval/EVAL.md).

## Framing assumptions

These assumptions bound the company, the corpus, and the demo. They are small on purpose. They do not change the shape of the architecture.

**One use case, one region pair.** The design’s first release is an HR assistant in the EU, with later phases for the roadmap agent, structured data, and a Canadian data plane. The POC stays on that HR case. Italy and Canada appear as `region` and `country` on documents and users, so a Canadian employee cannot see EU-only content. There is still one process and one index.

**Three people are enough to exercise authorization.** Giulia is an employee in Italy, Liam is an employee in Canada, and Sara is HR in Italy. That set covers country scope, a reserved HR document, own-versus-other contract reads, and a live group change.

**Fake sources stand in for company systems.** Policies simulate a document store such as SharePoint. The FAQ file simulates a portal export. The employee file simulates the HR system of record. The admin console writes only those files and `users.yaml`. The knowledge base notices changes by polling and reconciliation, the same way production notices source changes through connectors. A restore copies the original snapshot in `seed/` back onto those live files, so a demo can start again after edits and deletes. The steps are in [`RESTORE.md`](RESTORE.md).

**All data is invented and written by hand.** Policies, FAQs, contracts, and users are chosen so the hard cases exist: a superseded Italian smart-working policy, country-specific FAQs, an HR-only salary-band document, and personal leave balances. Tests use a frozen copy in `eval/data/`, so a demo edit cannot change the golden scores.

**The platform returns content; the demo assistant writes the answer.** The design keeps the knowledge base from generating final answers, so different agents can share it. The MCP tools follow that rule. The Streamlit chat is a thin HR agent on top: it calls the tools, cites title and version, and refuses to invent a fact when no source is returned.

**Identity is a session, not a login.** Choosing a user in the chat stands in for authentication. The MCP server starts with `KB_USER_ID`. The model cannot pass a user, group, or region as a tool argument.

**Freshness is a poll interval, not zero delay.** The design already treats every copy as slightly behind the source. The POC polls every 10 seconds and reconciles every minute. Exact personal values skip the copy and are read live.

**Permissions are groups plus region, and they fail closed.** A document is visible when the session user shares at least one group with it and the regions match. Missing identity, a failed check, or a deleted document hides the result. Employee contracts add a second rule: a person may read their own record, and HR may read any record.

**Sources already expose the metadata the canonical model needs.** Policy front matter and FAQ fields carry scope, region, country, groups, validity, authority, and explicit supersession. The POC does not infer those fields from unstructured files.

## Component substitutions

Each production component is replaced by a simpler piece that keeps the same contract. What is lost is scale, durability, or operational machinery, not the behaviour the POC is checking.

| Production design | POC | What stays the same | What is left out |
| --- | --- | --- | --- |
| Kafka on Amazon MSK | An `events` table in SQLite, read by one worker | Events keyed by document id, ordered processing, idempotent writes, replay | Multiple consumers, retention, throughput |
| Temporal | A Python worker with simple retries | Each pipeline step can be repeated without a double publish | Resume of long jobs after a crash |
| Document connectors and webhook receiver | Polling connectors for policies and FAQs | Same connector contract: content, permissions, create/update event | The webhook path, which would start the same pipeline |
| OpenSearch | Embedded LanceDB | Hybrid BM25 + vector search with reciprocal rank fusion, plus filters on groups, region, and validity | Cluster scale and replicas |
| Aurora and S3 | SQLite for documents, versions, events, and audit; a folder of originals | Document versions and originals kept for reprocessing | Durability and Object Lock |
| Cohere Embed on Bedrock | Local multilingual MiniLM via fastembed | Semantic search in Italian and English | Quality of the larger regional model |
| Okta and OpenFGA | `users.yaml` plus the checks in `kb/authz.py` | Filter, then re-check; fail closed; a group change applies immediately | Real identity lifecycle, SCIM, unmatched accounts |
| Live reads from source systems | `query_records` on `employees.json` | Exact salary and remaining leave are not copied into the index | A real HR API, CDC, and warehouse metrics |
| Separate data planes per region | A `region` field and a search filter | An EU employee and a Canadian employee do not see each other’s regional documents | Physical residency, separate indexes, cross-region control plane |
| Ten read-only MCP tools | Five tools: `search_knowledge`, `get_document`, `get_document_history`, `describe_capabilities`, `query_records` | One server, session identity, citations, audit of returned and discarded hits | Entity tools, glossary lookup, typed warehouse queries, feedback |
| Agent products built by other teams | One Claude HR assistant, with a quoted-search fallback when no API key is set | The agent cites sources and never sees permission internals | Conversation memory, a shared client library, many agent types |

The console is not part of the knowledge base. It plays the company systems. It never writes `kb.db` or LanceDB.

## What was kept, because it is the proof

These choices are small in code and large in the design. Cutting them would stop the POC from testing the architecture.

- Canonical ids: `source:id` for a document, `document#version#position` for a chunk. The content hash is a field, not part of the id.
- Chunks inherit scope, region, validity, and groups, and carry a header so a section can be cited on its own.
- If the content hash is unchanged, only metadata is updated and embeddings are not recomputed.
- A new version is written beside the previous one. Search returns only the current version. History remains available through `get_document_history`.
- Publication is idempotent. Replaying the same event yields the same index.
- Deletes hide the document at once and remove its chunks. The reconciler covers sources that do not emit delete events. If more than half of a source disappears in one pass, the source pauses until the mass delete is confirmed.
- Conflict handling follows the design order: matching scope, validity on the requested date, explicit supersession, authority, then effective date. The winning hit records what it was preferred to, and why.
- Every tool result goes through the final permission check. The audit log records the user, the tool, what was returned, and what was discarded.
- Employee salary and remaining leave stay in the source file. Search of the index does not return those figures.

## What was left out

These parts belong to the production design. None of them is required to show that the HR slice of the architecture works.

**Later design phases.** The structured path (ELT, warehouse, dbt, semantic layer), the entity graph, and the shared glossary are phase 2. The Canadian data plane, more source types, and cross-region disaster recovery are phase 3.

**Knowledge representation beyond documents.** There is no entity graph, no mention linking, and no glossary. Cross-department questions such as “this customer asked for this feature, which team owns it” are out of scope. The design already rejects a full LLM-extracted knowledge graph; the POC simply does not build the smaller graph either.

**The other MCP tools.** `find_entities`, `get_entity`, `get_related`, `lookup_term`, and `report_feedback` are absent. `query_records` exists only for live employee contracts, not for warehouse metrics.

**Pipeline and retrieval extras.** No PII detection, no Cohere reranker, no model gateway, no classification beyond groups. Hybrid search uses reciprocal rank fusion only.

**Identity and sharing models from real systems.** No Okta, no OpenFGA, no folder inheritance, no per-person shares, no unmatched source accounts. The design’s fail-closed rule for unmapped shares is not exercised.

**Ingestion paths the HR demo does not need.** No webhooks, no CDC, no ELT, no source rate limits, no separate topics for backfill versus updates, no schema registry.

**Operations at production scale.** No Kubernetes, no read replicas, no multi-region residency, no disaster recovery, no load or failure testing, no cost measurement. Latency on a few dozen documents says nothing about p95 at 200 queries per second.

**Agent-side risks the platform does not own.** The design notes that indirect prompt injection remains a risk for agents that read retrieved text. The POC returns content as data through read-only tools; it does not test that agents keep retrieved text separate from instructions.

## Limits of what a passing POC means

A working demo and a green golden set support the design claims in the first table. They do not support the claims the substitutions deliberately dropped.

- The corpus is a handful of policies, FAQs, and three contracts. Recall on twenty authored questions is an indication, not a production estimate.
- Permissions are group intersection. Real sources have sharing models the POC does not reproduce, so a production connector still has to prove it can copy those permissions faithfully.
- Region is a metadata filter. It shows that residency can be enforced at query time. It does not show separate regional data planes.
- Polling every 10 seconds shows that the index can follow the sources without a human rewrite. It does not meet the design’s 5-minute webhook target or its 1-hour polling target under real API limits.
- The local embedding model is enough for Italian and English HR questions. It is not evidence that multilingual retrieval will hold on millions of mixed documents.
- The assistant can run without a model key by quoting search hits. That fallback shows the tools. It is not the LLM evaluation.

The substitutions keep the architecture’s contracts: canonical documents, one agent access layer, request-time authorization, live reads for exact values, and automatic propagation of change and deletion. Replacing SQLite with Kafka and Aurora, LanceDB with OpenSearch, and `users.yaml` with Okta and OpenFGA is a change of machinery. It is not a change of those contracts.
