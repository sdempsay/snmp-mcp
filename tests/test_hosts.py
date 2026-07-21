"""Tests for host map parsing and resolution."""

from __future__ import annotations

import pytest

from org.dempsay.mcp.snmp.hosts import parse_hosts, resolve_target


def test_parse_hosts() -> None:
    mapping = parse_hosts({"hosts": {"gateway": "192.168.1.1", "zk1": "10.0.0.1"}})
    assert mapping["gateway"] == "192.168.1.1"


def test_resolve_literal_ip() -> None:
    display, ip = resolve_target("127.0.0.1", {})
    assert display == "127.0.0.1"
    assert ip == "127.0.0.1"


def test_resolve_via_map() -> None:
    display, ip = resolve_target("loop", {"loop": "127.0.0.1"})
    assert display == "loop"
    assert ip == "127.0.0.1"


def test_resolve_unknown_name_fails() -> None:
    with pytest.raises(ValueError, match="cannot resolve"):
        resolve_target("this-host-should-not-exist.invalid", {})
