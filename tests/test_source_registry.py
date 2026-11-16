"""Unit tests for the authoritative regulatory source registry and update checks."""

import pytest
from src.source_registry import (
    OFFICIAL_SOURCES,
    check_source_availability,
    check_source_updates,
    generate_search_query_url,
    get_cached_source_check,
    get_official_sources,
)


def test_get_official_sources():
    """Verify that official source catalogue contains required authorities and metadata."""
    sources = get_official_sources()
    assert len(sources) >= 5

    source_ids = [s["id"] for s in sources]
    assert "SRC-CDSCO-NEWDRUGS" in source_ids
    assert "SRC-CDSCO-CTD-2010" in source_ids
    assert "SRC-ICH-CTD" in source_ids
    assert "SRC-EMA-ICH-M4" in source_ids
    assert "SRC-FDA-DRUG-GUIDANCE" in source_ids

    for s in sources:
        assert "url" in s
        assert s["url"].startswith("http")
        assert "authority" in s
        assert "jurisdiction" in s
        assert "source_status" in s


def test_generate_search_query_url():
    """Verify Google discovery search query link generation."""
    url = generate_search_query_url("cdsco.gov.in", "pharmaceutical guidance")
    assert "google.com/search" in url
    assert "site%3Acdsco.gov.in" in url
    assert "pharmaceutical+guidance" in url


def test_check_source_updates_structure(monkeypatch):
    """Verify that check_source_updates returns structured honest output without crashing."""
    # Test with very short timeout so test runs swiftly
    result = check_source_updates(timeout_sec=0.5)

    assert "checked_at" in result
    assert "total_sources" in result
    assert "reachable_count" in result
    assert "unreachable_count" in result
    assert "results" in result
    assert result["total_sources"] == len(OFFICIAL_SOURCES)

    for item in result["results"]:
        assert "source" in item
        assert "url" in item
        assert "status" in item
        assert "details" in item


def test_check_source_availability_alias():
    """Verify check_source_availability is an exact function alias."""
    assert check_source_availability is check_source_updates

