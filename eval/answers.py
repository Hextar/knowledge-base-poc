"""Normalize assistant answers before similarity scoring."""

from __future__ import annotations

import re

CITATION = re.compile(r"\[\d+\]")
BOLD = re.compile(r"\*\*(.+?)\*\*")
SOURCE_BLOCK = re.compile(r"\n[ \t]*---[ \t]*\n[\s\S]*\Z")
BLOCKQUOTE = re.compile(r"^>.*(?:\n|$)", re.MULTILINE)
SPACE_BEFORE_PUNCT = re.compile(r"\s+([.,;:!?])")


def normalize_answer(answer: str) -> str:
    # Strip citations and quoted sources so similarity scores the factual answer.
    text = SOURCE_BLOCK.sub("", answer or "")
    text = BLOCKQUOTE.sub("", text)
    text = CITATION.sub("", text)
    text = BOLD.sub(r"\1", text)
    text = text.replace("*", "")
    text = SPACE_BEFORE_PUNCT.sub(r"\1", text)
    return " ".join(text.split()).strip()
