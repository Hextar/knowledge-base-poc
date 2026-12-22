"""LanceDB table, hybrid search, and current-version filtering."""

from __future__ import annotations

from typing import Any

import lancedb
from lancedb.index import FTS
from lancedb.rerankers import RRFReranker

from kb.config import EMBED_DIM, lance_dir
from kb.models import Chunk
from kb.pipeline.embed import embed_query
from kb.store import get_document

TABLE = "chunks"


def _db() -> lancedb.DBConnection:
    path = lance_dir()
    path.mkdir(parents=True, exist_ok=True)
    return lancedb.connect(str(path))


def _empty_row() -> dict[str, Any]:
    return {
        "chunk_id": "",
        "doc_id": "",
        "source": "",
        "version": 0,
        "position": 0,
        "title": "",
        "section": "",
        "text": "",
        "body": "",
        "scope": "",
        "region": "",
        "country": "",
        "groups": ["employees"],
        "valid_from": "",
        "valid_to": "",
        "effective_date": "",
        "supersedes": "",
        "authority": 0,
        "language": "",
        "updated_at": "",
        "is_current": False,
        "vector": [0.0] * EMBED_DIM,
    }


def open_table() -> lancedb.table.Table:
    db = _db()
    if db.table_exists([TABLE]):
        return db.open_table(TABLE)
    # LanceDB needs a schema row to create the table; delete the placeholder immediately.
    table = db.create_table(TABLE, [_empty_row()])
    table.delete("chunk_id = ''")
    _ensure_fts(table)
    return table


def _ensure_fts(table: lancedb.table.Table) -> None:
    names = {index.name for index in table.list_indices()}
    if "text_idx" in names:
        return
    table.create_index(
        "text",
        config=FTS(
            base_tokenizer="icu",
            stem=False,
            remove_stop_words=False,
            lower_case=True,
        ),
    )


def refresh_index(table: lancedb.table.Table | None = None) -> None:
    tbl = table or open_table()
    _ensure_fts(tbl)
    tbl.optimize()


def chunk_to_row(chunk: Chunk) -> dict[str, Any]:
    if chunk.vector is None:
        raise ValueError(f"chunk {chunk.chunk_id} has no vector")
    return {
        "chunk_id": chunk.chunk_id,
        "doc_id": chunk.doc_id,
        "source": chunk.source,
        "version": chunk.version,
        "position": chunk.position,
        "title": chunk.title,
        "section": chunk.section,
        "text": chunk.text,
        "body": chunk.body,
        "scope": chunk.scope,
        "region": chunk.region,
        "country": chunk.country,
        "groups": list(chunk.groups),
        "valid_from": chunk.valid_from,
        "valid_to": chunk.valid_to,
        "effective_date": chunk.effective_date,
        "supersedes": chunk.supersedes,
        "authority": chunk.authority,
        "language": chunk.language,
        "updated_at": chunk.updated_at,
        "is_current": chunk.is_current,
        "vector": chunk.vector,
    }


def _quote(value: str) -> str:
    return value.replace("'", "''")


def doc_filter(doc_id: str) -> str:
    return f"doc_id = '{_quote(doc_id)}'"


def doc_version_filter(doc_id: str, version: int) -> str:
    return f"{doc_filter(doc_id)} AND version = {int(version)}"


def chunk_ids_filter(chunk_ids: list[str]) -> str:
    ids = ", ".join(f"'{_quote(chunk_id)}'" for chunk_id in chunk_ids)
    return f"chunk_id IN ({ids})"


def upsert_chunks(chunks: list[Chunk]) -> None:
    if not chunks:
        return
    table = open_table()
    table.delete(chunk_ids_filter([chunk.chunk_id for chunk in chunks]))
    table.add([chunk_to_row(chunk) for chunk in chunks])
    refresh_index(table)


def mark_current(doc_id: str, version: int) -> None:
    # Clear is_current on every chunk of the document, then mark only this version.
    table = open_table()
    table.update(where=doc_filter(doc_id), values={"is_current": False})
    table.update(
        where=doc_version_filter(doc_id, version),
        values={"is_current": True},
    )


def update_metadata(doc_id: str, values: dict[str, Any]) -> None:
    table = open_table()
    table.update(where=f"{doc_filter(doc_id)} AND is_current = true", values=values)


def delete_doc_chunks(doc_id: str, keep_version: int | None = None) -> None:
    table = open_table()
    if keep_version is None:
        table.delete(doc_filter(doc_id))
    else:
        table.delete(f"{doc_filter(doc_id)} AND version != {int(keep_version)}")
    refresh_index(table)


def prefilter_sql(region: str, groups: list[str], today: str) -> str:
    # Coarse filter before ranking. The final authz check still runs on every hit.
    group_list = ", ".join(f"'{_quote(group)}'" for group in groups) or "''"
    return (
        "is_current = true AND "
        f"(region = 'ALL' OR region = '{_quote(region)}') AND "
        f"array_has_any(groups, [{group_list}]) AND "
        f"(valid_from = '' OR valid_from <= '{today}') AND "
        f"(valid_to = '' OR valid_to >= '{today}')"
    )


def hybrid_search(
    query: str,
    region: str,
    groups: list[str],
    today: str,
    limit: int = 12,
) -> list[dict[str, Any]]:
    """Vector + full-text search, fused with RRF, after a permission prefilter."""
    table = open_table()
    if table.count_rows() == 0:
        return []
    vector = embed_query(query)
    where = prefilter_sql(region, groups, today)
    rows = (
        table.search(query_type="hybrid", vector_column_name="vector", fts_columns="text")
        .vector(vector)
        .text(query)
        .where(where, prefilter=True)
        .rerank(RRFReranker())
        .limit(limit)
        .to_list()
    )
    return [_clean_row(row) for row in rows]


def _clean_row(row: dict[str, Any]) -> dict[str, Any]:
    cleaned = dict(row)
    cleaned.pop("vector", None)
    groups = cleaned.get("groups")
    if groups is not None and not isinstance(groups, list):
        cleaned["groups"] = list(groups)
    return cleaned


def current_chunks_for(doc_id: str) -> list[dict[str, Any]]:
    table = open_table()
    if table.count_rows() == 0:
        return []
    rows = table.search().where(f"{doc_filter(doc_id)} AND is_current = true").limit(100).to_list()
    return [_clean_row(row) for row in rows]


def chunks_for_version(doc_id: str, version: int) -> list[dict[str, Any]]:
    table = open_table()
    if table.count_rows() == 0:
        return []
    rows = table.search().where(doc_version_filter(doc_id, version)).limit(100).to_list()
    return [_clean_row(row) for row in rows]


def index_matches_current(doc_id: str, version: int) -> bool:
    chunks = current_chunks_for(doc_id)
    return bool(chunks) and all(int(chunk["version"]) == int(version) for chunk in chunks)


def belongs_to_current_version(row: dict[str, Any]) -> bool:
    # LanceDB can still hold an older chunk; SQLite is the source of the current version.
    doc = get_document(row["doc_id"])
    if doc is None or doc["deleted"]:
        return False
    return int(row["version"]) == int(doc["current_version"])
