"""Local multilingual embeddings via fastembed."""

from __future__ import annotations

from functools import lru_cache

from fastembed import TextEmbedding

from kb.config import EMBED_MODEL, embed_cache_dir


@lru_cache(maxsize=1)
def _model() -> TextEmbedding:
    # Load once per process. The cache lives under DATA_DIR so tests stay isolated.
    cache = embed_cache_dir()
    cache.mkdir(parents=True, exist_ok=True)
    return TextEmbedding(model_name=EMBED_MODEL, cache_dir=str(cache))


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    vectors = list(_model().embed(texts))
    return [vector.astype(float).tolist() for vector in vectors]


def embed_query(query: str) -> list[float]:
    return embed_texts([query])[0]
