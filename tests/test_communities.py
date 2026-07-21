"""Tests for CIDR community matching."""

from __future__ import annotations

import pytest

from org.dempsay.mcp.snmp.communities import parse_communities


def test_longest_prefix_wins() -> None:
    table = parse_communities(
        {
            "communities": [
                {"network": "10.0.0.0/8", "community": "wide"},
                {"network": "10.1.0.0/16", "community": "narrow"},
            ]
        }
    )
    assert table.resolve("10.1.2.3") == "narrow"
    assert table.resolve("10.2.0.1") == "wide"


def test_same_prefix_first_listed_wins() -> None:
    table = parse_communities(
        {
            "communities": [
                {"network": "192.168.1.0/24", "community": "first"},
                {"network": "192.168.1.0/24", "community": "second"},
            ]
        }
    )
    assert table.resolve("192.168.1.10") == "first"


def test_no_match_raises() -> None:
    table = parse_communities(
        {"communities": [{"network": "192.168.0.0/16", "community": "lab"}]}
    )
    with pytest.raises(ValueError, match="no community rule"):
        table.resolve("10.0.0.1")


def test_host_bits_allowed() -> None:
    table = parse_communities(
        {"communities": [{"network": "192.168.1.0/24", "community": "ro"}]}
    )
    assert table.resolve("192.168.1.1") == "ro"
