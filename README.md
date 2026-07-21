# snmp-mcp

Local **stdio MCP server** for **SNMPv2c** read-only queries. Community strings come from a CIDR config file; agents call low-level `snmp_get` / `snmp_walk` with numeric or MIB-qualified OIDs.

Product requirements: [PRD.md](PRD.md).

## Requirements

- Python 3.11+
- net-snmp CLI tools on `PATH` (`snmpget`, `snmpwalk`) — used for get/walk and MIB name resolution

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Config

### Communities (required)

```yaml
# ~/.config/snmp-mcp/communities.yaml
communities:
  - network: 192.168.1.0/24
    community: readonly
  - network: 10.0.0.0/8
    community: secret-ro
```

Matching uses **longest prefix**; if two rules share the same prefix length, the **first listed** wins. No match → tool error (no default community).

### Hosts (optional)

```yaml
# ~/.config/snmp-mcp/hosts.yaml
hosts:
  gateway: 192.168.1.1
  zk1: 10.0.1.10
```

## Run (MCP client)

```bash
snmp-mcp --communities ~/.config/snmp-mcp/communities.yaml \
         --hosts ~/.config/snmp-mcp/hosts.yaml
```

| Flag | Env | Default |
|------|-----|---------|
| `--communities` | `SNMP_MCP_COMMUNITIES` | required |
| `--hosts` | `SNMP_MCP_HOSTS` | none |
| `--mib-dir` | `SNMP_MCP_MIB_DIR` | bundled + system as applicable |
| `--timeout` | `SNMP_MCP_TIMEOUT` | `3` |
| `--retries` | `SNMP_MCP_RETRIES` | `1` |
| `--max-walk-results` | `SNMP_MCP_MAX_WALK_RESULTS` | `1000` |

### Example Cursor / Claude MCP config

```json
{
  "mcpServers": {
    "snmp": {
      "command": "/path/to/snmp-mcp/.venv/bin/snmp-mcp",
      "args": [
        "--communities",
        "/Users/you/.config/snmp-mcp/communities.yaml"
      ]
    }
  }
}
```

## Tools

- **`snmp_get(hosts, oids, port?)`** — one host or list; one OID or list
- **`snmp_walk(hosts, oid, port?, max_results?)`** — capped walk; `truncated: true` if cut

### Common OIDs

| Question | OID |
|----------|-----|
| Uptime | `SNMPv2-MIB::sysUpTime.0` |
| OS / description | `SNMPv2-MIB::sysDescr.0` |
| System name | `SNMPv2-MIB::sysName.0` |
| Interfaces | walk `IF-MIB::ifDescr` |

Add vendor MIBs without rebuilding: `--mib-dir ~/mibs/vendor`.

## Tests

```bash
pytest
```

## Demo checklist

1. Point `--communities` at a CIDR covering a lab device (or local snmpd).
2. `snmp_get` `SNMPv2-MIB::sysDescr.0` on that host.
3. `snmp_get` `SNMPv2-MIB::sysUpTime.0`.
4. Small `snmp_walk` under system or IF-MIB.
5. Multi-host get (one invalid CIDR host should fail independently).
6. Host outside all CIDRs → clear community error.

## Implementation notes

- **Language:** Python MVP; Kotlin possible later (same contracts). See PRD.
- **SNMP engine:** net-snmp CLI (`snmpget` / `snmpwalk`) with bundled MIBs under `org.dempsay.mcp.snmp.mibs`.
- **Package:** import `org.dempsay.mcp.snmp`; console script `snmp-mcp`.

## Original goals (principal notes)

1. MCP service wrapping snmpwalk-family tools or a small open-source SNMP reader  
2. stdio MCP server  
3. Community keys from a file by CIDR  
4. Basic walks and queries  
5. Human questions (“uptime of 192.168.1.1”, “OS of …”) and later inventory/groups  
