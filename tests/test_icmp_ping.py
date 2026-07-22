"""ICMP ping helper unit tests (no live network required)."""

from __future__ import annotations

from org.dempsay.mcp.snmp.icmp_ping import _parse_rtt_ms, ping_hosts


def test_parse_rtt_macos_style() -> None:
    out = "64 bytes from 127.0.0.1: icmp_seq=0 ttl=64 time=0.042 ms\n"
    assert _parse_rtt_ms(out) == 0.042


def test_parse_rtt_summary() -> None:
    out = "round-trip min/avg/max/stddev = 1.0/2.5/4.0/0.5 ms\n"
    assert _parse_rtt_ms(out) == 2.5


def test_ping_localhost() -> None:
    results = ping_hosts("127.0.0.1", count=1, timeout_seconds=2.0)
    assert len(results) == 1
    assert results[0]["ok"] is True
    assert results[0]["address"] == "127.0.0.1"
