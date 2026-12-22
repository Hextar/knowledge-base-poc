"""Requirement 5.2: FAQ records become canonical documents with a stable region."""

from __future__ import annotations

from kb.pipeline.normalize import from_faq


def test_faq_region_defaults_from_country_when_omitted() -> None:
    italy = from_faq({"id": "faq-it", "question": "Q", "answer": "A", "country": "IT"})
    canada = from_faq({"id": "faq-ca", "question": "Q", "answer": "A", "country": "CA"})
    worldwide = from_faq({"id": "faq-all", "question": "Q", "answer": "A", "country": "ALL"})
    other = from_faq({"id": "faq-us", "question": "Q", "answer": "A", "country": "US"})

    assert italy.region == "EU"
    assert canada.region == "CA"
    assert worldwide.region == "ALL"
    assert other.region == "US"


def test_faq_region_keeps_an_explicit_value() -> None:
    doc = from_faq(
        {
            "id": "faq-it",
            "question": "Q",
            "answer": "A",
            "country": "IT",
            "region": "EU",
        }
    )
    assert doc.region == "EU"
