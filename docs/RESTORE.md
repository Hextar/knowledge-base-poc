# Restore original mocked data

The admin console edits the live fake company systems in `data/sources/` and `data/users.yaml`. After a demo, those files can hold policy edits, deleted FAQs, extra documents, changed leave balances, or a user with a group removed. Restore puts the original snapshot back so the journey can start again.

## How to restore

1. Open the console at http://localhost:8502.
2. Open **STATO DELLE FONTI**.
3. Check **Confermo il ripristino dei dati originali**.
4. Press **Ripristina dati originali**.

The console copies `seed/` onto the live files. The worker then catches up on the next cycle, usually within about 10 seconds. **Esegui riconciliazione** is not required: restore already asks the worker to poll and reconcile.

## What restore writes

Restore rewrites only the live mocked sources and users:

| Live path | Restored from |
| --- | --- |
| `data/sources/policies/` | `seed/sources/policies/` |
| `data/sources/faq.json` | `seed/sources/faq.json` |
| `data/sources/employees.json` | `seed/sources/employees.json` |
| `data/users.yaml` | `seed/users.yaml` |

Policy files that exist only in the live folder, such as a document created during the demo, are removed. FAQ rows, contracts, and groups return to the seed values.

The console still never writes `kb.db` or LanceDB. It writes a `restore.request` file in `data/`. The worker reads that file, resumes a source that paused after a mass delete, polls the restored files, and reconciles documents that disappeared.

## What restore leaves alone

- `eval/data/`: the frozen corpus used by pytest, the golden set, and LLM evaluation. A demo restore cannot change those scores.
- Knowledge-base history: versions already published stay in the store. After restore, an edited policy is published again with the original text, so the current answer matches the seed while earlier versions remain in history.
- Chat sessions: the selected user and the conversation stay as they are. Ask again after the worker has caught up.

## Three copies of the corpus

| Copy | Role |
| --- | --- |
| `seed/` | Original live mocked data. Restore reads this snapshot. The console does not edit it. |
| `data/` | Live demo corpus. The console writes here. |
| `eval/data/` | Frozen evaluation corpus. Some figures differ from the live demo, for example Giulia's salary. |

`seed/` matches the original live files, not `eval/data/`. After restore, Giulia's contract is 45.000 EUR a year and Sara belongs to `hr`.

## After a mass delete

Journey step 7 deletes most policies and pauses the policies source. Restore puts the policy files back and the worker resumes the source, so the earlier questions can be asked again. Confirming the mass delete is a different action: it tombstones the missing documents. Restore can still bring those documents back, because the files return to the source and polling republishes them.
