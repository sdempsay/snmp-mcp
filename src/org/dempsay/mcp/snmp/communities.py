"""Load and match SNMPv2c communities by CIDR."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class CommunityRule:
    """One CIDR → community mapping."""

    network: ipaddress.IPv4Network | ipaddress.IPv6Network
    community: str


@dataclass(frozen=True)
class CommunityTable:
    """Ordered community rules with longest-prefix match."""

    rules: tuple[CommunityRule, ...]

    def resolve(self, address: str) -> str:
        """Return community for an IP string, or raise ValueError if none match."""
        ip = ipaddress.ip_address(address)
        best: CommunityRule | None = None
        best_prefix = -1
        for rule in self.rules:
            if ip in rule.network and rule.network.prefixlen > best_prefix:
                best = rule
                best_prefix = rule.network.prefixlen
        if best is None:
            raise ValueError(f"no community rule matches address {address}")
        return best.community


def load_communities(path: Path) -> CommunityTable:
    """Load communities YAML from path."""
    raw_text = path.read_text(encoding="utf-8")
    data = yaml.safe_load(raw_text)
    return parse_communities(data)


def parse_communities(data: Any) -> CommunityTable:
    """Parse communities structure from already-loaded YAML data."""
    if data is None:
        raise ValueError("communities file is empty")
    if not isinstance(data, dict):
        raise ValueError("communities root must be a mapping")
    items = data.get("communities")
    if items is None:
        raise ValueError("missing top-level 'communities' list")
    if not isinstance(items, list):
        raise ValueError("'communities' must be a list")

    rules: list[CommunityRule] = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"communities[{index}] must be a mapping")
        network_raw = item.get("network")
        community = item.get("community")
        if network_raw is None or community is None:
            raise ValueError(f"communities[{index}] requires network and community")
        if not isinstance(network_raw, str) or not isinstance(community, str):
            raise ValueError(f"communities[{index}] network and community must be strings")
        if community == "":
            raise ValueError(f"communities[{index}] community must not be empty")
        try:
            network = ipaddress.ip_network(network_raw, strict=False)
        except ValueError as exc:
            raise ValueError(f"communities[{index}] invalid network: {network_raw}") from exc
        rules.append(CommunityRule(network=network, community=community))

    if not rules:
        raise ValueError("communities list must not be empty")
    return CommunityTable(rules=tuple(rules))
