# ACTIONS — snmp-mcp

Running work log (newest at bottom).

## 2026-07-21

- Drafted and refined `PRD.md` from README notes + principal interview.
- Locked: Python MVP, Kotlin later; package `org.dempsay.mcp.snmp`; deps `mcp`/PyYAML/pytest; CLI/env flags; walk cap 1000; extensible MIBs.
- Committed PRD; entered implementation mode.
- Scaffolded Python package `org.dempsay.mcp.snmp`, `pyproject.toml`, CLI `snmp-mcp`.
- SNMP spike: chose **net-snmp CLI** (`snmpget`/`snmpwalk`) over pysnmp for MIB path reliability and speed to MVP; system dep documented.
- Implemented communities (longest-prefix), hosts map, service multi-host, FastMCP tools, bundled standard MIBs, unit tests (14 passed).
- Updated README with install/config/MCP client snippet/demo checklist.
