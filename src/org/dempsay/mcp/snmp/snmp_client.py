"""SNMP client factory: netsnmp CLI (default when available) or pysnmp."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Protocol

from org.dempsay.mcp.snmp.snmp_types import SnmpHostResult, SnmpVarbind

# Re-export types for existing imports
__all__ = [
    "SnmpClient",
    "SnmpHostResult",
    "SnmpVarbind",
    "create_snmp_client",
    "default_backend",
]


class SnmpClient(Protocol):
    """Backend protocol used by SnmpService."""

    def get(
        self,
        *,
        host: str,
        address: str,
        community: str,
        oids: list[str],
        port: int = 161,
    ) -> SnmpHostResult: ...

    def walk(
        self,
        *,
        host: str,
        address: str,
        community: str,
        oid: str,
        port: int = 161,
        max_results: int | None = None,
    ) -> SnmpHostResult: ...


def default_backend() -> str:
    """Prefer netsnmp CLI when present (faster; no asyncio conflict under FastMCP)."""
    env = os.environ.get("SNMP_MCP_BACKEND")
    if env is not None and env.strip() != "":
        return env.strip().lower()
    if shutil.which("snmpget") and shutil.which("snmpwalk"):
        return "netsnmp"
    return "pysnmp"


def create_snmp_client(
    *,
    mib_dirs: list[Path],
    timeout: float = 3.0,
    retries: int = 1,
    max_walk_results: int = 1000,
    backend: str | None = None,
) -> SnmpClient:
    """Create an SNMP client.

    backend: ``netsnmp`` (default when snmpget/snmpwalk on PATH) or ``pysnmp``.
    Override with arg or env ``SNMP_MCP_BACKEND``.
    """
    name = (backend or default_backend()).strip().lower()
    if name in ("pysnmp", "python", "pure"):
        from org.dempsay.mcp.snmp.snmp_client_pysnmp import PysnmpClient

        return PysnmpClient(
            mib_dirs=mib_dirs,
            timeout=timeout,
            retries=retries,
            max_walk_results=max_walk_results,
        )
    if name in ("netsnmp", "net-snmp", "cli"):
        from org.dempsay.mcp.snmp.snmp_client_netsnmp import NetsnmpClient

        return NetsnmpClient(
            mib_dirs=mib_dirs,
            timeout=timeout,
            retries=retries,
            max_walk_results=max_walk_results,
        )
    raise ValueError(f"unknown SNMP backend: {name!r} (use pysnmp or netsnmp)")
