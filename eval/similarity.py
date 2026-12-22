"""Cosine similarity of local multilingual embeddings."""

from __future__ import annotations

import math

from eval.answers import normalize_answer
from kb.pipeline.embed import embed_texts


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if left_norm == 0.0 or right_norm == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (left_norm * right_norm)))


def answer_similarity(answer: str, ground_truth: str) -> float:
    # Exact match after normalization scores 1. Otherwise compare embeddings.
    left = normalize_answer(answer)
    right = normalize_answer(ground_truth)
    if not left or not right:
        return 0.0
    if left == right:
        return 1.0
    vectors = embed_texts([left, right])
    return cosine_similarity(vectors[0], vectors[1])
