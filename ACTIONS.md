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
- Live demo attempt against 172.23.71.1: ICMP and SNMPv2c/v1 get timed out (no response). Route present via en0/10.6.66.1. Service path works for negative CIDR case. Device reachability/ACL/community still open.
- Corrected target IP to 172.23.7.1 community mcp: full demo green (sysDescr, uptime, multi-host CIDR miss, ifDescr walk truncated=true). Device: RouterOS CCR2004 TibitMikroTik.
- Packaging/docs: README install via pipx/uv/pip; Claude Desktop + OpenCode MCP registration; examples/ config snippets.
- Bumped package version to **1.0.0**.
- Documented wheel build (`python -m build` → `dist/snmp_mcp-1.0.0-py3-none-any.whl`) for scp + pip/pipx install on another machine.
- Private Pavlov MIBs under `private-mibs/` (fixed for net-snmp .txt modules); auto-load `~/.config/snmp-mcp/mibs`; `--mib-dir` docs.
- Created branch **`feature/pysnmp`** off master (`6be5ee2`) to experiment with pysnmp instead of wrapping `snmpget`/`snmpwalk`.
- Implemented dual backend: default **pysnmp** (`snmp_client_pysnmp.py`), fallback **netsnmp** CLI; `--backend` / `SNMP_MCP_BACKEND`. Live test vs 172.23.7.1: named get + system walk OK. Deps: `pysnmp`, `pysmi`. Version `1.1.0.dev0`.
