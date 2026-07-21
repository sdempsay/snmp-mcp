"""Tests for snmp CLI output parsing and redaction."""

from __future__ import annotations

from org.dempsay.mcp.snmp.snmp_client_netsnmp import _parse_output, _redact_community


def test_parse_typed_line() -> None:
    out = "SNMPv2-MIB::sysDescr.0 = STRING: Linux box 6.1\n"
    vbs = _parse_output(out)
    assert len(vbs) == 1
    assert vbs[0].oid == "SNMPv2-MIB::sysDescr.0"
    assert vbs[0].type_name == "STRING"
    assert "Linux" in vbs[0].value


def test_parse_untyped_line() -> None:
    out = "iso.3.6.1.2.1.1.3.0 = 12345\n"
    vbs = _parse_output(out)
    assert vbs[0].value == "12345"


def test_redact_community() -> None:
    assert "***" in _redact_community("auth fail community secret-ro", "secret-ro")
