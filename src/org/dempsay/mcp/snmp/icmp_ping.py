"""ICMP reachability via system ping (agent-optional, separate from SNMP)."""

from __future__ import annotations

import platform
import re
import subprocess
from typing import Any

from org.dempsay.mcp.snmp.hosts import resolve_target

_RTT_RE = re.compile(
    r"(?:time[= ]|rtt min/avg/max/(?:mdev|stddev) = [\d.]+/)(?P<ms>[\d.]+)\s*ms",
    re.IGNORECASE,
)


def ping_hosts(
    hosts: str | list[str],
    host_map: dict[str, str] | None = None,
    *,
    count: int = 1,
    timeout_seconds: float = 2.0,
) -> list[dict[str, Any]]:
    """Ping one or more hosts. Returns one result dict per requested host."""
    if isinstance(hosts, str):
        host_list = [hosts]
    else:
        host_list = list(hosts)
    mapping = host_map or {}
    return [
        _ping_one(h, mapping, count=count, timeout_seconds=timeout_seconds) for h in host_list
    ]


def _ping_one(
    host: str,
    host_map: dict[str, str],
    *,
    count: int,
    timeout_seconds: float,
) -> dict[str, Any]:
    try:
        display, address = resolve_target(host, host_map)
    except ValueError as exc:
        return {"host": host, "ok": False, "error": str(exc)}

    count = max(1, min(count, 5))
    timeout_seconds = max(0.5, min(timeout_seconds, 10.0))
    system = platform.system().lower()

    if system == "darwin":
        # macOS: -c count, -W timeout in milliseconds
        cmd = [
            "ping",
            "-c",
            str(count),
            "-W",
            str(int(timeout_seconds * 1000)),
            address,
        ]
    elif system == "windows":
        cmd = ["ping", "-n", str(count), "-w", str(int(timeout_seconds * 1000)), address]
    else:
        # Linux: -c count, -W timeout seconds (integer)
        cmd = [
            "ping",
            "-c",
            str(count),
            "-W",
            str(max(1, int(timeout_seconds))),
            address,
        ]

    try:
        completed = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_seconds * count + 5.0,
        )
    except subprocess.TimeoutExpired:
        return {
            "host": display,
            "address": address,
            "ok": False,
            "error": "ping timed out",
        }
    except OSError as exc:
        return {
            "host": display,
            "address": address,
            "ok": False,
            "error": f"failed to run ping: {exc}",
        }

    output = (completed.stdout or "") + (completed.stderr or "")
    if completed.returncode != 0:
        return {
            "host": display,
            "address": address,
            "ok": False,
            "error": "no reply" if "100.0% packet loss" in output or "0 received" in output else (
                output.strip().splitlines()[-1] if output.strip() else f"exit {completed.returncode}"
            ),
        }

    rtt_ms = _parse_rtt_ms(output)
    result: dict[str, Any] = {
        "host": display,
        "address": address,
        "ok": True,
    }
    if rtt_ms is not None:
        result["rtt_ms"] = rtt_ms
    return result


def _parse_rtt_ms(output: str) -> float | None:
    # Prefer final summary line avg on Linux/macOS: rtt min/avg/max = a/b/c
    for line in reversed(output.splitlines()):
        if "min/avg/max" in line or "round-trip" in line:
            # rtt min/avg/max/mdev = 1.2/3.4/5.6/0.1 ms
            parts = line.split("=")
            if len(parts) >= 2:
                nums = parts[-1].strip().replace("ms", "").strip().split("/")
                if len(nums) >= 2:
                    try:
                        return float(nums[1])  # avg
                    except ValueError:
                        pass
        match = re.search(r"time[= ]([\d.]+)\s*ms", line, re.IGNORECASE)
        if match:
            try:
                return float(match.group(1))
            except ValueError:
                pass
    match = _RTT_RE.search(output)
    if match:
        try:
            return float(match.group("ms"))
        except ValueError:
            return None
    return None
