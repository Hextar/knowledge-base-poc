# Architettura

- La console scrive solo nelle fonti e in `users.yaml`, mai in `kb.db` o in LanceDB.
- L'identità dell'utente si fissa all'avvio della sessione e non è mai un argomento dei tool.
- Ogni risultato passa dal controllo finale in `kb/authz.py`; se il controllo fallisce, il risultato viene scartato (fail closed).
- L'ID di un documento è `fonte:ID nella fonte`, quello di un chunk è `documento#versione#posizione`; l'hash non entra negli ID.
- Ogni passo della pipeline è idempotente: rielaborare lo stesso evento produce lo stesso risultato.
- I chunk che non appartengono alla versione corrente non vengono mai restituiti.
