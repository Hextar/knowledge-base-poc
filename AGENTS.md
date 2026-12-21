# Regole per l'assistente di sviluppo

Queste regole valgono a ogni sessione. Sono le stesse di una review.

## Perimetro

- Implementa solo i requisiti di `Requisiti POC` e cita il numero del requisito nel messaggio di commit.
- Se un requisito è ambiguo, chiedi invece di decidere da solo.
- Non creare né modificare i dati in `data/sources/` e `data/users.yaml`: li scrive l'autore.
- Non creare né modificare i dati in `eval/data/`: è il corpus congelato della valutazione, e la console non lo aggiorna.

## Architettura

- La console scrive solo nelle fonti e in `users.yaml`, mai in `kb.db` o in LanceDB.
- L'identità dell'utente si fissa all'avvio della sessione e non è mai un argomento dei tool.
- Ogni risultato passa dal controllo finale in `kb/authz.py`; se il controllo fallisce, il risultato viene scartato (fail closed).
- L'ID di un documento è `fonte:ID nella fonte`, quello di un chunk è `documento#versione#posizione`; l'hash non entra negli ID.
- Ogni passo della pipeline è idempotente: rielaborare lo stesso evento produce lo stesso risultato.
- I chunk che non appartengono alla versione corrente non vengono mai restituiti.

## Codice e dipendenze

- Python 3.12 con type hint, moduli piccoli secondo la struttura della sezione 8.
- Nessuna dipendenza fuori dalla tabella della sezione 8 senza chiedere.
- Nessuna chiave nel codice: solo variabili d'ambiente da `.env`.
- Per le API di LanceDB, dell'SDK MCP e di Streamlit, controlla la documentazione della versione installata invece di andare a memoria.

## Test e consegna

- Scrivi il test prima del codice, a partire dai passi della user journey.
- Esegui `uv run pytest` prima di dichiarare finito un passo, e mostra il risultato.
- Non modificare un test per farlo passare senza dirlo, e non indebolire mai i test sui permessi.
- Un commit per passo, piccolo e leggibile.
