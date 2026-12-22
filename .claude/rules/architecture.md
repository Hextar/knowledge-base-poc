# Architecture

- The console writes only to sources and to `users.yaml`, never to `kb.db` or LanceDB.
- The user's identity is fixed at session start and is never a tool argument.
- Every result goes through the final check in `kb/authz.py`; if the check fails, the result is discarded (fail closed).
- A document ID is `source:ID in the source`, a chunk ID is `document#version#position`; the hash is not part of the IDs.
- Every pipeline step is idempotent: reprocessing the same event produces the same result.
- Chunks that do not belong to the current version are never returned.
