"""MCP stdio server for snmp-mcp."""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from org.dempsay.mcp.snmp.communities import load_communities
from org.dempsay.mcp.snmp.hosts import load_hosts
from org.dempsay.mcp.snmp.icmp_ping import ping_hosts
from org.dempsay.mcp.snmp.service import SnmpService, bundled_mib_dir
from org.dempsay.mcp.snmp.snmp_client import create_snmp_client

INSTRUCTIONS = """\
You are talking to snmp-mcp, a read-only SNMPv2c MCP server (plus optional ICMP ping).

BATCHING (important for speed):
- snmp_get accepts hosts as a string OR a list, and oids as a string OR a list.
- ALWAYS put every scalar OID you need for a host into ONE snmp_get oids list.
  Different MIBs (SNMPv2, HOST-RESOURCES, UCD, enterprise 29941) in one call is fine —
  one SNMP GET PDU. Do NOT call snmp_get once per OID.
- For many hosts with the same OIDs, pass hosts as a list in ONE snmp_get.
  Do NOT call snmp_get once per host unless hosts need different OID sets.
- Use snmp_walk only for tables (interfaces, etc.), never for single scalars.

UNREACHABLE HOSTS (important for reports):
- snmp_get returns one result object per requested host. Failures have ok=false and error.
- Inventory and health tables MUST include every host in scope, including failures
  (SNMP Reachable = no, other cells = —). Never filter to ok=true only.

ICMP vs SNMP:
- icmp_ping is a separate tool. Use it when you want host/path reachability independent of SNMP.
- Ping OK + SNMP fail often means snmpd/ACL/community issues; both fail often means host/path down.
- ICMP may be filtered; do not treat ping failure as definitive without SNMP context.
- Agent decides when to call icmp_ping (optional). Do not replace snmp_get with ping.

Tools:
- snmp_get(hosts, oids, port?) — multi-host + multi-OID GET (preferred for health/inventory)
- snmp_walk(hosts, oid, port?, max_results?) — WALK under one root (capped; truncated=true if cut)
- icmp_ping(hosts, count?, timeout_seconds?) — ICMP echo; multi-host list OK

OID forms:
- Numeric: 1.3.6.1.2.1.1.3.0
- MIB name: SNMPv2-MIB::sysDescr.0 , IF-MIB::ifDescr

Common scalars:
- OS/kernel description → SNMPv2-MIB::sysDescr.0
- System name → SNMPv2-MIB::sysName.0
- OS uptime (human) → HOST-RESOURCES-MIB::hrSystemUptime.0 (use display field; not sysUpTime.0)
- Load 1/5/15 → UCD-SNMP-MIB::laLoad.1 .2 .3
- Mem avail/total → UCD-SNMP-MIB::memAvailReal.0 / memTotalReal.0
- Reboot required → 1.3.6.1.4.1.29941.3.1 (no .0)
- OS VERSION_ID → 1.3.6.1.4.1.29941.3.2 (no .0)
- OS PRETTY_NAME → 1.3.6.1.4.1.29941.3.3 (no .0)

Community strings are chosen by CIDR config. Never invent communities.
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
        """SNMPv2c GET — batch many OIDs and many hosts in one call.

        Args:
            hosts: One hostname/IP or a list of them. Prefer a list for fleet queries.
            oids: One OID or a list. Put ALL needed scalars in one list (any MIBs mixed OK).
            port: UDP port (default 161).

        Returns a list with **one entry per requested host** (same order as hosts).
        Failed hosts have ok=false and error set — still include them in reports;
        do not drop unreachable hosts from inventory/health tables.
        Do not call once per OID; one multi-OID get is one SNMP PDU.
        """
        return get_service().snmp_get(hosts=hosts, oids=oids, port=port)

    @mcp.tool()
    def snmp_walk(
        hosts: str | list[str],
        oid: str,
        port: int = 161,
        max_results: int | None = None,
    ) -> list[dict[str, Any]]:
        """SNMPv2c WALK under one root OID (tables only — not for single scalars).

        Args:
            hosts: One host or a list of hosts.
            oid: Walk root only (e.g. IF-MIB::ifDescr). For many scalars use snmp_get instead.
            port: UDP port (default 161).
            max_results: Cap rows per host (default server max; truncated=true if cut).
        """
        return get_service().snmp_walk(hosts=hosts, oid=oid, port=port, max_results=max_results)

    @mcp.tool()
    def icmp_ping(
        hosts: str | list[str],
        count: int = 1,
        timeout_seconds: float = 2.0,
    ) -> list[dict[str, Any]]:
        """ICMP echo (ping) — separate from SNMP; use when the agent wants L3 reachability.

        Args:
            hosts: One hostname/IP or a list (same host map as SNMP tools).
            count: Echo requests per host (1–5, default 1).
            timeout_seconds: Per-probe timeout (default 2).

        Returns one object per host: ok, optional rtt_ms, or error.
        Optional: call for hosts with snmp_get ok=false to distinguish down vs SNMP-only fail.
        """
        return ping_hosts(
            hosts,
            host_map,
            count=count,
            timeout_seconds=timeout_seconds,
        )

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
