"""SNMPv2c get/walk via pysnmp (pure Python)."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any

from org.dempsay.mcp.snmp.snmp_types import (
    SnmpHostResult,
    SnmpVarbind,
    enrich_timeticks_varbind,
    format_timeticks_centiseconds,
)

_COLON_OID = re.compile(
    r"^(?P<module>[A-Za-z0-9_-]+)::(?P<name>[A-Za-z0-9_-]+)(?P<indexes>(?:\.\d+)*)$"
)


def _run_coro(coro: Any) -> Any:
    """Run an async coroutine from sync code, including under a running event loop.

    FastMCP tools often execute while an asyncio loop is already running.
    ``asyncio.run()`` fails in that case; run the work on a fresh loop in a
    worker thread instead.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    import concurrent.futures

    def _in_thread() -> Any:
        return asyncio.run(coro)

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(_in_thread).result()


class PysnmpClient:
    """Async pysnmp backend with a sync get/walk surface."""

    def __init__(
        self,
        *,
        mib_dirs: list[Path],
        timeout: float = 3.0,
        retries: int = 1,
        max_walk_results: int = 1000,
    ) -> None:
        self._mib_dirs = mib_dirs
        self._timeout = timeout
        self._retries = retries
        self._max_walk_results = max_walk_results

    def get(
        self,
        *,
        host: str,
        address: str,
        community: str,
        oids: list[str],
        port: int = 161,
    ) -> SnmpHostResult:
        if not oids:
            return SnmpHostResult(host=host, address=address, ok=False, error="oids must not be empty")
        try:
            return _run_coro(
                self._get_async(
                    host=host,
                    address=address,
                    community=community,
                    oids=oids,
                    port=port,
                )
            )
        except Exception as exc:  # noqa: BLE001 — tool-level error
            return SnmpHostResult(
                host=host,
                address=address,
                ok=False,
                error=_redact(str(exc), community),
            )

    def walk(
        self,
        *,
        host: str,
        address: str,
        community: str,
        oid: str,
        port: int = 161,
        max_results: int | None = None,
    ) -> SnmpHostResult:
        limit = self._max_walk_results if max_results is None else max_results
        try:
            return _run_coro(
                self._walk_async(
                    host=host,
                    address=address,
                    community=community,
                    oid=oid,
                    port=port,
                    limit=limit,
                )
            )
        except Exception as exc:  # noqa: BLE001
            return SnmpHostResult(
                host=host,
                address=address,
                ok=False,
                error=_redact(str(exc), community),
            )

    async def _get_async(
        self,
        *,
        host: str,
        address: str,
        community: str,
        oids: list[str],
        port: int,
    ) -> SnmpHostResult:
        from pysnmp.hlapi.v1arch.asyncio import (
            CommunityData,
            SnmpDispatcher,
            UdpTransportTarget,
            get_cmd,
        )

        dispatcher = SnmpDispatcher()
        auth = CommunityData(community, mpModel=1)
        transport = await UdpTransportTarget.create(
            (address, port),
            timeout=self._timeout,
            retries=self._retries,
        )
        var_types = [self._to_object_type(o) for o in oids]
        err_ind, err_stat, err_idx, var_binds = await get_cmd(
            dispatcher,
            auth,
            transport,
            *var_types,
        )
        if err_ind:
            return SnmpHostResult(
                host=host,
                address=address,
                ok=False,
                error=_redact(str(err_ind), community),
            )
        if err_stat:
            return SnmpHostResult(
                host=host,
                address=address,
                ok=False,
                error=f"SNMP error status={err_stat} index={err_idx}",
            )
        return SnmpHostResult(
            host=host,
            address=address,
            ok=True,
            varbinds=tuple(_varbind(vb) for vb in var_binds),
        )

    async def _walk_async(
        self,
        *,
        host: str,
        address: str,
        community: str,
        oid: str,
        port: int,
        limit: int,
    ) -> SnmpHostResult:
        from pysnmp.hlapi.v1arch.asyncio import (
            CommunityData,
            SnmpDispatcher,
            UdpTransportTarget,
            is_end_of_mib,
            walk_cmd,
        )

        dispatcher = SnmpDispatcher()
        auth = CommunityData(community, mpModel=1)
        transport = await UdpTransportTarget.create(
            (address, port),
            timeout=self._timeout,
            retries=self._retries,
        )
        root_type = self._to_object_type(oid)
        root_prefix = _numeric_oid_guess(oid)
        collected: list[SnmpVarbind] = []
        truncated = False

        async for err_ind, err_stat, err_idx, var_binds in walk_cmd(
            dispatcher,
            auth,
            transport,
            root_type,
        ):
            if err_ind:
                if collected:
                    break
                return SnmpHostResult(
                    host=host,
                    address=address,
                    ok=False,
                    error=_redact(str(err_ind), community),
                )
            if err_stat:
                if collected:
                    break
                return SnmpHostResult(
                    host=host,
                    address=address,
                    ok=False,
                    error=f"SNMP error status={err_stat} index={err_idx}",
                )
            if is_end_of_mib(var_binds):
                break

            stop = False
            for vb in var_binds:
                name = _oid_str(vb[0])
                if root_prefix and not _under_prefix(name, root_prefix):
                    # First row establishes numeric root if request was symbolic
                    if not root_prefix[:1].isdigit() and name[:1].isdigit():
                        # Derive prefix from first OID by walking up is hard;
                        # use parent of first returned for symbolic roots.
                        root_prefix = _parent_prefix_from_first(name, oid)
                        if not _under_prefix(name, root_prefix):
                            stop = True
                            break
                    else:
                        stop = True
                        break
                collected.append(_varbind(vb))
                if len(collected) >= limit:
                    truncated = True
                    stop = True
                    break
            if stop:
                break

        return SnmpHostResult(
            host=host,
            address=address,
            ok=True,
            varbinds=tuple(collected),
            truncated=truncated,
        )

    def _to_object_type(self, oid: str) -> Any:
        from pysnmp.hlapi.v1arch.asyncio import ObjectIdentity, ObjectType

        text = oid.strip()
        match = _COLON_OID.match(text)
        if match:
            module = match.group("module")
            name = match.group("name")
            indexes = [int(p) for p in match.group("indexes").split(".") if p]
            identity: Any = ObjectIdentity(module, name, *indexes)
            identity = self._maybe_add_mib_sources(identity)
            return ObjectType(identity)
        if text[:1].isdigit() or text.startswith("."):
            return ObjectType(ObjectIdentity(text.lstrip(".")))
        identity = ObjectIdentity(text)
        identity = self._maybe_add_mib_sources(identity)
        return ObjectType(identity)

    def _maybe_add_mib_sources(self, identity: Any) -> Any:
        """Attach ASN.1 MIB dirs only when pysmi is available (private MIBs)."""
        if not self._mib_dirs:
            return identity
        try:
            import pysmi  # noqa: F401
        except ImportError:
            return identity
        for directory in self._mib_dirs:
            if directory.is_dir():
                identity = identity.add_asn1_mib_source(f"file://{directory.resolve()}")
        return identity


def _varbind(vb: Any) -> SnmpVarbind:
    name = _oid_str(vb[0])
    value_obj = vb[1]
    type_name = type(value_obj).__name__
    # TimeTicks: expose raw hundredths + human display
    if type_name == "TimeTicks" or "TimeTicks" in type_name:
        try:
            cs = int(value_obj)
            return SnmpVarbind(
                oid=name,
                value=str(cs),
                type_name="TimeTicks",
                display=format_timeticks_centiseconds(cs),
            )
        except (TypeError, ValueError):
            pass
    if hasattr(value_obj, "prettyPrint"):
        value = value_obj.prettyPrint()
    else:
        value = str(value_obj)
    return enrich_timeticks_varbind(
        SnmpVarbind(oid=name, value=value, type_name=type_name)
    )


def _oid_str(obj: Any) -> str:
    if hasattr(obj, "getOid"):
        try:
            return str(obj.getOid())
        except Exception:  # noqa: BLE001
            pass
    text = str(obj)
    # Prefer trailing numeric form when pretty string has mixed content
    if text[:1].isdigit():
        return text
    return text


def _numeric_oid_guess(oid: str) -> str:
    text = oid.strip().lstrip(".")
    if text[:1].isdigit():
        return text
    return text


def _parent_prefix_from_first(first_oid: str, request_oid: str) -> str:
    """When walk starts from a symbolic MIB name, keep rows under the first OID's parent chain.

    Uses the first returned OID and trims one index component if request looks like a scalar,
    otherwise keeps the branch implied by the first object under the requested concept.
    """
    # For system group walks, first OID is often system.sysDescr.0 → prefix system = drop last
    # For table walks, harder. Use: if request ends with .0 or ::name.0, drop last component.
    if request_oid.rstrip().endswith(".0") or request_oid.rstrip().endswith("::sysDescr.0"):
        parts = first_oid.split(".")
        return ".".join(parts[:-1]) if len(parts) > 1 else first_oid
    # Branch walk (e.g. system): first is …1.1.0 → prefix …1
    parts = first_oid.split(".")
    if len(parts) >= 2 and parts[-1] == "0":
        return ".".join(parts[:-1])
    return first_oid.rsplit(".", 1)[0] if "." in first_oid else first_oid


def _under_prefix(oid: str, prefix: str) -> bool:
    if not prefix:
        return True
    if oid == prefix or oid.startswith(prefix + "."):
        return True
    # Symbolic prefix cannot be compared to numeric oid until refined
    if not prefix[:1].isdigit():
        return True
    return False


def _redact(text: str, community: str) -> str:
    if not community:
        return text
    return text.replace(community, "***")
