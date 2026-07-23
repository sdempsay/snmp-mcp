"""Orchestrate host resolve, community match, and SNMP calls."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable

from org.dempsay.mcp.snmp.communities import CommunityTable
from org.dempsay.mcp.snmp.hosts import resolve_target
from org.dempsay.mcp.snmp.snmp_client import SnmpClient
from org.dempsay.mcp.snmp.snmp_types import SnmpHostResult

# Cap concurrent host probes (each may spawn netsnmp subprocess).
_MAX_WORKERS = 32


class SnmpService:
    """Application service used by MCP tools."""

    def __init__(
        self,
        *,
        communities: CommunityTable,
        host_map: dict[str, str],
        client: SnmpClient,
    ) -> None:
        self._communities = communities
        self._host_map = host_map
        self._client = client

    def snmp_get(
        self,
        hosts: str | list[str],
        oids: str | list[str],
        port: int = 161,
    ) -> list[dict[str, Any]]:
        host_list = _as_list(hosts)
        oid_list = _as_list(oids)
        return _map_hosts_parallel(
            host_list,
            lambda host: self._one_get(host, oid_list, port),
        )

    def snmp_walk(
        self,
        hosts: str | list[str],
        oid: str,
        port: int = 161,
        max_results: int | None = None,
    ) -> list[dict[str, Any]]:
        host_list = _as_list(hosts)
        return _map_hosts_parallel(
            host_list,
            lambda host: self._one_walk(host, oid, port, max_results),
        )

    def _one_get(self, host: str, oids: list[str], port: int) -> dict[str, Any]:
        try:
            display, address = resolve_target(host, self._host_map)
            community = self._communities.resolve(address)
        except ValueError as exc:
            return {"host": host, "ok": False, "error": str(exc)}
        result = self._client.get(
            host=display,
            address=address,
            community=community,
            oids=oids,
            port=port,
        )
        return _result_dict(result)

    def _one_walk(
        self,
        host: str,
        oid: str,
        port: int,
        max_results: int | None,
    ) -> dict[str, Any]:
        try:
            display, address = resolve_target(host, self._host_map)
            community = self._communities.resolve(address)
        except ValueError as exc:
            return {"host": host, "ok": False, "error": str(exc)}
        result = self._client.walk(
            host=display,
            address=address,
            community=community,
            oid=oid,
            port=port,
            max_results=max_results,
        )
        return _result_dict(result)


def _as_list(value: str | list[str]) -> list[str]:
    if isinstance(value, str):
        return [value]
    return list(value)


def _map_hosts_parallel(
    host_list: list[str],
    fn: Callable[[str], dict[str, Any]],
) -> list[dict[str, Any]]:
    """Run per-host work concurrently; return results in the same order as host_list."""
    if not host_list:
        return []
    if len(host_list) == 1:
        return [fn(host_list[0])]

    workers = min(_MAX_WORKERS, len(host_list))
    results: list[dict[str, Any] | None] = [None] * len(host_list)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        future_map = {pool.submit(fn, host): idx for idx, host in enumerate(host_list)}
        for future in as_completed(future_map):
            idx = future_map[future]
            try:
                results[idx] = future.result()
            except Exception as exc:  # noqa: BLE001 — surface as host error, keep batch going
                host = host_list[idx]
                results[idx] = {
                    "host": host,
                    "ok": False,
                    "error": f"probe failed: {exc}",
                }
    return [r if r is not None else {"host": host_list[i], "ok": False, "error": "no result"}
            for i, r in enumerate(results)]


def _result_dict(result: SnmpHostResult) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "host": result.host,
        "address": result.address,
        "ok": result.ok,
    }
    if result.error is not None:
        payload["error"] = result.error
    if result.ok:
        payload["varbinds"] = [
            {
                "oid": vb.oid,
                "value": vb.value,
                **({"type": vb.type_name} if vb.type_name else {}),
                **({"display": vb.display} if vb.display else {}),
            }
            for vb in result.varbinds
        ]
        if result.truncated:
            payload["truncated"] = True
    return payload


def bundled_mib_dir() -> Path:
    """Directory of MIBs shipped with the package."""
    return Path(__file__).resolve().parent / "mibs"
