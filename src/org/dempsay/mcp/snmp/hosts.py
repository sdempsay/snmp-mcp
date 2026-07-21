"""Optional friendly-name host map and address resolution."""

from __future__ import annotations

import socket
from pathlib import Path
from typing import Any

import yaml


def load_hosts(path: Path | None) -> dict[str, str]:
    """Load optional hosts YAML. Empty dict if path is None."""
    if path is None:
        return {}
    raw_text = path.read_text(encoding="utf-8")
    data = yaml.safe_load(raw_text)
    return parse_hosts(data)


def parse_hosts(data: Any) -> dict[str, str]:
    """Parse hosts mapping from YAML data."""
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError("hosts root must be a mapping")
    items = data.get("hosts", data)
    if items is None:
        return {}
    if not isinstance(items, dict):
        raise ValueError("'hosts' must be a mapping of name → address")
    result: dict[str, str] = {}
    for name, address in items.items():
        if not isinstance(name, str) or not isinstance(address, str):
            raise ValueError("host names and addresses must be strings")
        if name == "" or address == "":
            raise ValueError("host names and addresses must not be empty")
        result[name] = address
    return result


def resolve_target(name_or_address: str, host_map: dict[str, str]) -> tuple[str, str]:
    """Resolve tool host arg to (display_name, ip_string).

    Uses host map if present, then DNS. Returns the first resolved address only.
    """
    candidate = host_map.get(name_or_address, name_or_address)
    try:
        infos = socket.getaddrinfo(candidate, None, type=socket.SOCK_DGRAM)
    except socket.gaierror as exc:
        raise ValueError(f"cannot resolve host {name_or_address!r}: {exc}") from exc
    if not infos:
        raise ValueError(f"cannot resolve host {name_or_address!r}: no addresses")
    # getaddrinfo returns (family, type, proto, canonname, sockaddr)
    sockaddr = infos[0][4]
    ip = sockaddr[0]
    return name_or_address, ip
