"""SNMPv2c get/walk via net-snmp CLI (fallback backend)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

from org.dempsay.mcp.snmp.snmp_types import (
    SnmpHostResult,
    SnmpVarbind,
    enrich_timeticks_varbind,
)


class NetsnmpClient:
    """Thin wrapper around snmpget / snmpwalk."""

    def __init__(
        self,
        *,
        mib_dirs: list[Path],
        timeout: float = 3.0,
        retries: int = 1,
        max_walk_results: int = 1000,
        snmpget_bin: str | None = None,
        snmpwalk_bin: str | None = None,
    ) -> None:
        self._mib_dirs = mib_dirs
        self._timeout = timeout
        self._retries = retries
        self._max_walk_results = max_walk_results
        self._snmpget = snmpget_bin or shutil.which("snmpget")
        self._snmpwalk = snmpwalk_bin or shutil.which("snmpwalk")
        if self._snmpget is None or self._snmpwalk is None:
            raise RuntimeError(
                "net-snmp tools not found on PATH (need snmpget and snmpwalk)"
            )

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
            return SnmpHostResult(
                host=host,
                address=address,
                ok=False,
                error="oids must not be empty",
            )
        target = f"{address}:{port}" if port != 161 else address
        cmd = self._base_cmd(self._snmpget, community, target) + oids
        return self._run(host=host, address=address, cmd=cmd, community=community)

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
        target = f"{address}:{port}" if port != 161 else address
        limit = self._max_walk_results if max_results is None else max_results
        cmd = self._base_cmd(self._snmpwalk, community, target) + [oid]
        result = self._run(host=host, address=address, cmd=cmd, community=community)
        if not result.ok:
            return result
        varbinds = result.varbinds
        truncated = False
        if len(varbinds) > limit:
            varbinds = varbinds[:limit]
            truncated = True
        return SnmpHostResult(
            host=result.host,
            address=result.address,
            ok=True,
            varbinds=varbinds,
            truncated=truncated,
        )

    def _base_cmd(self, binary: str, community: str, target: str) -> list[str]:
        cmd = [
            binary,
            "-v",
            "2c",
            "-c",
            community,
            "-t",
            str(self._timeout),
            "-r",
            str(self._retries),
            # -OQ: compact "OID = value"
            # -Ot: TimeTicks as raw hundredths of a second (avoids d:h:m:s parse bugs)
            "-OQt",
        ]
        if self._mib_dirs:
            # net-snmp -M takes a path-separator list; leading + appends to defaults
            dirs = os.pathsep.join(str(p) for p in self._mib_dirs)
            cmd.extend(["-M", f"+{dirs}"])
            cmd.extend(["-m", "ALL"])
        cmd.append(target)
        return cmd

    def _run(
        self,
        *,
        host: str,
        address: str,
        cmd: list[str],
        community: str,
    ) -> SnmpHostResult:
        try:
            completed = subprocess.run(
                cmd,
                check=False,
                capture_output=True,
                text=True,
                timeout=max(30.0, self._timeout * (self._retries + 2) * 5),
            )
        except subprocess.TimeoutExpired:
            return SnmpHostResult(
                host=host,
                address=address,
                ok=False,
                error="snmp command timed out",
            )
        except OSError as exc:
            return SnmpHostResult(
                host=host,
                address=address,
                ok=False,
                error=f"failed to run snmp tool: {exc}",
            )

        stdout = completed.stdout or ""
        stderr = completed.stderr or ""
        redacted_err = _redact_community(stderr, community)
        if completed.returncode != 0:
            message = redacted_err.strip() or stdout.strip() or f"exit {completed.returncode}"
            return SnmpHostResult(
                host=host,
                address=address,
                ok=False,
                error=message,
            )

        varbinds = _parse_output(stdout)
        if not varbinds and redacted_err.strip():
            return SnmpHostResult(
                host=host,
                address=address,
                ok=False,
                error=redacted_err.strip(),
            )
        return SnmpHostResult(
            host=host,
            address=address,
            ok=True,
            varbinds=tuple(varbinds),
        )


# Type token must start with a letter so TimeTicks like "1:7:32:00" are not
# misparsed as type="1", value="7:32:00" (drops days).
_LINE_RE = re.compile(
    r"^(?P<oid>\S+)\s*=\s*(?:(?P<type>[A-Za-z][A-Za-z0-9\-]*):\s*)?(?P<value>.*)$"
)


def _parse_output(stdout: str) -> list[SnmpVarbind]:
    results: list[SnmpVarbind] = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line or line.startswith("End of MIB"):
            continue
        match = _LINE_RE.match(line)
        if not match:
            continue
        vb = SnmpVarbind(
            oid=match.group("oid"),
            type_name=match.group("type"),
            value=match.group("value").strip(),
        )
        results.append(enrich_timeticks_varbind(vb))
    return results


def _redact_community(text: str, community: str) -> str:
    if not community:
        return text
    return text.replace(community, "***")
