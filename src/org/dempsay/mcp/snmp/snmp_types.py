"""Shared SNMP result types (backend-agnostic)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SnmpVarbind:
    """One OID/value pair from get or walk."""

    oid: str
    value: str
    type_name: str | None = None


@dataclass(frozen=True)
class SnmpHostResult:
    """Per-host SNMP outcome."""

    host: str
    address: str
    ok: bool
    varbinds: tuple[SnmpVarbind, ...] = ()
    error: str | None = None
    truncated: bool = False
