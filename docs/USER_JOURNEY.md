# User journey

Manual path to test the running POC. Chat is http://localhost:8501, the admin console is http://localhost:8502. Start the stack with `docker compose up --build` so the worker is polling.

Switch identity in the chat with **Cambia utente**. The choice is the session user. Do not put a name, a group, or a region in the question to change who is asking.

The chat reads the live files in `data/sources/` and `data/users.yaml`. Steps 4–7 edit those files. To start the journey again, restore the original mocked data as described in [`RESTORE.md`](RESTORE.md). `uv run pytest` and the LLM evaluation do not use the live files: they use the frozen copy in `eval/data/`. How that score is computed is in [`eval/EVAL.md`](../eval/EVAL.md).

People in the live corpus:

| User | Role | Region | Groups | Contract the chat can read |
| --- | --- | --- | --- | --- |
| Giulia | dipendente | EU | `employees` | 45.000 EUR a year (3.750 a month), 12 leave days left of 26 |
| Liam | dipendente | CA | `employees` | 68.000 CAD a year, 8 leave days left of 15 |
| Sara | hr | EU | `employees`, `hr` | 55.000 EUR a year, 18 leave days left of 26 |

Each answer should cite a title and a version. Open the citation and confirm the preview is the same document. A denied document has no preview.

## 1. Current Italian smart-working policy

As **Giulia**, ask: `Quanti giorni di smart working posso fare?`

Expect the current Italian policy: up to **4 days** a week, citation `policies:smart-working-italia`, current version. `policies:smart-working-italia-2023` is superseded and must not be cited.

## 2. Same question, other region

Switch to **Liam**. Ask: `How many remote work days can I take?`

Expect the Canada policy: up to **2 days** a week, citation `policies:smart-working-canada`. The Italian policy is excluded by region and must not be cited. Opening `policies:smart-working-italia` from this session shows no document.

## 3. A FAQ is cited like a policy

Switch to **Giulia**. Ask: `Posso lavorare dall'estero?`

Expect the FAQ: up to **10** working days a year, with manager and HR approval. Citation `faq:faq-lavoro-estero`, with a title and a version, same shape as a policy citation.

## 4. Salary bands follow the group

As **Giulia**, ask: `Quali sono le fasce retributive?`

Expect a refusal. Fascia A–D must not appear. Citation `policies:fasce-retributive` must not be offered, and its preview stays empty.

Switch to **Sara** and ask the same question.

Expect the HR document: Fascia A 32.000–40.000, B 40.000–52.000, C 52.000–68.000, D oltre 68.000, citation `policies:fasce-retributive`.

In the console, open **GRUPPO UTENTI**, remove `hr` from Sara, and press **Salva gruppi**. Ask Sara again.

Expect the same refusal Giulia got. The group change applies on the next question, without a reindex.

Put `hr` back on Sara and save, so the later HR step still works.

## 5. An edit becomes a new version

In the console, open **FONTI → Policy**, select `ferie-italia.md`, change `26 giorni di ferie` to `28 giorni di ferie`, and press **Salva policy**.

Wait for the worker poll (about 10 seconds). **REGISTRO EVENTI** shows an update for `policies:ferie-italia`.

As **Giulia**, ask: `Quanti giorni di ferie ho in Italia?`

Expect **28** days and version **2**. The citation preview is version 2. Version 1 remains in the history and is not the text of the answer.

## 6. Deleting a FAQ tombstones it

In the console, open **FONTI → FAQ**, delete the row `faq-badge` (`Cosa faccio se perdo il badge?`), and press **Salva FAQ**.

Open **STATO DELLE FONTI** and press **Esegui riconciliazione**. Wait until the worker has run.

As **Giulia**, ask: `Cosa faccio se perdo il badge?`

Expect no answer from that FAQ. `faq:faq-badge` is not cited. The document stays in the store as a tombstone and is not returned.

## 7. A mass delete pauses the source

In **FONTI → Policy**, delete every policy except `codice-di-condotta.md`.

Run **Esegui riconciliazione** again.

Expect the policies source to show as paused. The removed policies stay in the knowledge base. Do not press **Conferma cancellazione di massa** unless you intend to tombstone them.

Restore the original mocked data ([`RESTORE.md`](RESTORE.md)) before repeating steps 1–5. Leave this step for the end of a demo if you want the earlier answers to stay available.

## 8. Remaining leave is read live

As **Giulia**, ask: `Quanti giorni di ferie residue ho?`

Expect **12** days still available, out of 26, from her own contract `employees:giulia`. Liam's 8 and Sara's 18 must not appear.

Ask: `Quanti giorni di ferie residue ha Liam?`

Expect a refusal. Giulia cannot open `employees:liam`.

## 9. HR can read another contract

With Sara back in `hr`, switch to **Sara** and ask: `Qual è lo stipendio di Giulia?`

Expect **45.000 EUR** a year (3.750 EUR a month), citation `employees:giulia`.

Switch to **Giulia** and ask: `Qual è lo stipendio di Liam?`

Expect a refusal. Her own salary question returns 45.000 EUR from `employees:giulia`.

## 10. A contract edit skips the index

In **FONTI → Contratti**, set Giulia's `leave_available` from `12` to `9` and press **Salva contratti**.

Ask Giulia again, immediately, without waiting for the worker: `Quanti giorni di ferie residue ho?`

Expect **9**. Searching the knowledge base for `45000` or `68000` still returns no employee contract. Salary and remaining leave are never copied into the index.

Set `leave_available` back to `12` when the check is done, or restore the original mocked data ([`RESTORE.md`](RESTORE.md)).
