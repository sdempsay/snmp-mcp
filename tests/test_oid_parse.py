"""Tests for pysnmp OID string parsing helpers."""

from __future__ import annotations

from org.dempsay.mcp.snmp.snmp_client_pysnmp import _COLON_OID, _under_prefix


def test_colon_oid_parse() -> None:
    match = _COLON_OID.match("SNMPv2-MIB::sysDescr.0")
    assert match is not None
    assert match.group("module") == "SNMPv2-MIB"
    assert match.group("name") == "sysDescr"
    assert match.group("indexes") == ".0"


def test_under_prefix() -> None:
    assert _under_prefix("1.3.6.1.2.1.1.1.0", "1.3.6.1.2.1.1")
    assert not _under_prefix("1.3.6.1.2.1.2.1.0", "1.3.6.1.2.1.1")
