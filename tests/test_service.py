"""Service-level tests with a fake SNMP client."""

from __future__ import annotations

from org.dempsay.mcp.snmp.communities import parse_communities
from org.dempsay.mcp.snmp.service import SnmpService
from org.dempsay.mcp.snmp.snmp_types import SnmpHostResult, SnmpVarbind


class FakeClient:
    def get(self, **kwargs):  # type: ignore[no-untyped-def]
        return SnmpHostResult(
            host=kwargs["host"],
            address=kwargs["address"],
            ok=True,
            varbinds=(SnmpVarbind(oid=kwargs["oids"][0], value="ok", type_name="STRING"),),
        )

    def walk(self, **kwargs):  # type: ignore[no-untyped-def]
        return SnmpHostResult(
            host=kwargs["host"],
            address=kwargs["address"],
            ok=True,
            varbinds=(SnmpVarbind(oid=kwargs["oid"] + ".1", value="1"),),
            truncated=False,
        )


def test_get_no_community() -> None:
    table = parse_communities(
        {"communities": [{"network": "10.0.0.0/8", "community": "ro"}]}
    )
    service = SnmpService(communities=table, host_map={}, client=FakeClient())  # type: ignore[arg-type]
    results = service.snmp_get(hosts="192.168.1.1", oids="SNMPv2-MIB::sysDescr.0")
    assert results[0]["ok"] is False
    assert "no community rule" in results[0]["error"]


def test_get_success() -> None:
    table = parse_communities(
        {"communities": [{"network": "127.0.0.0/8", "community": "ro"}]}
    )
    service = SnmpService(communities=table, host_map={}, client=FakeClient())  # type: ignore[arg-type]
    results = service.snmp_get(hosts="127.0.0.1", oids="1.3.6.1.2.1.1.1.0")
    assert results[0]["ok"] is True
    assert results[0]["varbinds"][0]["value"] == "ok"


def test_multi_host_partial() -> None:
    table = parse_communities(
        {"communities": [{"network": "127.0.0.0/8", "community": "ro"}]}
    )
    service = SnmpService(communities=table, host_map={}, client=FakeClient())  # type: ignore[arg-type]
    results = service.snmp_get(
        hosts=["127.0.0.1", "10.0.0.1"],
        oids="1.3.6.1.2.1.1.1.0",
    )
    assert results[0]["ok"] is True
    assert results[1]["ok"] is False


def test_multi_host_preserves_order() -> None:
    table = parse_communities(
        {
            "communities": [
                {"network": "127.0.0.0/8", "community": "ro"},
                {"network": "10.0.0.0/8", "community": "ro"},
            ]
        }
    )
    service = SnmpService(communities=table, host_map={}, client=FakeClient())  # type: ignore[arg-type]
    hosts = [f"127.0.0.{i}" for i in range(1, 9)] + ["10.0.0.1"]
    results = service.snmp_get(hosts=hosts, oids="1.3.6.1.2.1.1.1.0")
    assert len(results) == len(hosts)
    # FakeClient sets host=display from resolve_target (IP when no map)
    assert [r["host"] for r in results] == hosts
