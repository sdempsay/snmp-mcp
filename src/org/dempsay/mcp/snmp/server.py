"""MCP stdio server for snmp-mcp."""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from org.dempsay.mcp.snmp.communities import load_communities
from org.dempsay.mcp.snmp.hosts import load_hosts
from org.dempsay.mcp.snmp.service import SnmpService, bundled_mib_dir
from org.dempsay.mcp.snmp.snmp_client import create_snmp_client

INSTRUCTIONS = """\
You are talking to snmp-mcp, a read-only SNMPv2c MCP server.

Tools:
- snmp_get(hosts, oids, port?): GET one or more OIDs from one host or a list of hosts
- snmp_walk(hosts, oid, port?, max_results?): WALK under a root OID (capped; truncated=true if cut)

OID forms:
- Numeric: 1.3.6.1.2.1.1.3.0
- MIB name: SNMPv2-MIB::sysUpTime.0 , SNMPv2-MIB::sysDescr.0 , IF-MIB::ifDescr

Common questions:
- Uptime → SNMPv2-MIB::sysUpTime.0 (TimeTicks; hundredths of a second)
- OS / description → SNMPv2-MIB::sysDescr.0
- System name → SNMPv2-MIB::sysName.0
- Interfaces → walk IF-MIB::ifDescr or IF-MIB::ifName

If private MIBs are loaded (e.g. --mib-dir or ~/.config/snmp-mcp/mibs):
- Pavlov root → enterprises.29941
- Reboot required → 1.3.6.1.4.1.29941.3.1 or PAVLOV-SECURITY::rebootRequired (0=no, 1=yes)
- Docker running → 1.3.6.1.4.1.29941.1.1 (pass scripts: usually NO .0 suffix)
- Prefer numeric Pavlov OIDs if names fail; do not append .0 for pass-based leaves

OS uptime for humans → HOST-RESOURCES-MIB::hrSystemUptime.0 (not sysUpTime.0).

Community strings are chosen automatically from the server config by CIDR.
Never invent community strings. Prefer MIB names when available for standard MIBs.
"""


def run_server(
    *,
    communities_path: Path,
    hosts_path: Path | None,
    mib_dirs: list[Path],
    timeout: float,
    retries: int,
    max_walk_results: int,
    log_level: str,
    backend: str | None = None,
) -> None:
    logging.basicConfig(level=getattr(logging, log_level.upper(), logging.WARNING), stream=sys.stderr)
    log = logging.getLogger("snmp-mcp")

    communities = load_communities(communities_path)
    host_map = load_hosts(hosts_path)

    all_mib_dirs = [bundled_mib_dir(), *mib_dirs]
    # Keep only existing dirs so net-snmp does not warn loudly
    existing = [p for p in all_mib_dirs if p.is_dir()]
    if not existing:
        log.warning("no MIB directories found; numeric OIDs still work")

    # Lazy client construction so import/backend errors surface on first tool use.
    service_holder: dict[str, SnmpService] = {}

    def get_service() -> SnmpService:
        if "svc" not in service_holder:
            client = create_snmp_client(
                mib_dirs=existing,
                timeout=timeout,
                retries=retries,
                max_walk_results=max_walk_results,
                backend=backend,
            )
            service_holder["svc"] = SnmpService(
                communities=communities,
                host_map=host_map,
                client=client,
            )
        return service_holder["svc"]

    mcp = FastMCP("snmp-mcp", instructions=INSTRUCTIONS)

    @mcp.tool()
    def snmp_get(
        hosts: str | list[str],
        oids: str | list[str],
        port: int = 161,
    ) -> list[dict[str, Any]]:
        """SNMPv2c GET. hosts and oids may be a single string or a list."""
        return get_service().snmp_get(hosts=hosts, oids=oids, port=port)

    @mcp.tool()
    def snmp_walk(
        hosts: str | list[str],
        oid: str,
        port: int = 161,
        max_results: int | None = None,
    ) -> list[dict[str, Any]]:
        """SNMPv2c WALK under oid. Results capped; see truncated flag."""
        return get_service().snmp_walk(hosts=hosts, oid=oid, port=port, max_results=max_results)

    @mcp.resource("snmp://help/common-oids")
    def common_oids() -> str:
        return (
            "SNMPv2-MIB::sysDescr.0 — system description / OS\n"
            "SNMPv2-MIB::sysUpTime.0 — uptime (TimeTicks, 1/100 s)\n"
            "SNMPv2-MIB::sysName.0 — system name\n"
            "SNMPv2-MIB::sysObjectID.0 — vendor object id\n"
            "IF-MIB::ifDescr — interface descriptions (walk)\n"
            "IF-MIB::ifOperStatus — interface operational status (walk)\n"
        )

    mcp.run(transport="stdio")
