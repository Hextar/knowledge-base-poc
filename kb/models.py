"""Canonical document and chunk identifiers."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def metadata_hash(payload: dict[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def make_doc_id(source: str, source_id: str) -> str:
    return f"{source}:{source_id}"


def make_chunk_id(doc_id: str, version: int, position: int) -> str:
    return f"{doc_id}#{version}#{position}"


@dataclass
class CanonicalDocument:
    doc_id: str
    source: str
    source_id: str
    title: str
    content: str
    content_hash: str
    scope: str
    region: str
    country: str
    groups: list[str]
    valid_from: str
    valid_to: str
    effective_date: str
    supersedes: str
    authority: int
    language: str
    original_path: str
    extra: dict[str, Any] = field(default_factory=dict)

    def metadata_payload(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "scope": self.scope,
            "region": self.region,
            "country": self.country,
            "groups": sorted(self.groups),
            "valid_from": self.valid_from,
            "valid_to": self.valid_to,
            "effective_date": self.effective_date,
            "supersedes": self.supersedes,
            "authority": self.authority,
            "language": self.language,
        }

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    source: str
    version: int
    position: int
    title: str
    section: str
    text: str
    body: str
    scope: str
    region: str
    country: str
    groups: list[str]
    valid_from: str
    valid_to: str
    effective_date: str
    supersedes: str
    authority: int
    language: str
    updated_at: str
    is_current: bool
    vector: list[float] | None = None
