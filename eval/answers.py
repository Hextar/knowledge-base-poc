"""Normalize assistant answers before similarity scoring."""

from __future__ import annotations

import re

CITATION = re.compile(r"\[\d+\]")
BOLD = re.compile(r"\*\*(.+?)\*\*")
QUOTE_PREFIX = re.compile(r"^>\s?", re.MULTILINE)


def normalize_answer(answer: str) -> str:
    text = QUOTE_PREFIX.sub("", answer or "")
    text = CITATION.sub("", text)
    text = BOLD.sub(r"\1", text)
    text = text.replace("*", "")
    return " ".join(text.split()).strip()
