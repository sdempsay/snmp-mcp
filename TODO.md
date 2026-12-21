# TODO — snmp-mcp

| ID | Task | Status |
|----|------|--------|
| T0 | PRD written and committed | complete |
| T1 | Scaffold Python package (`org.dempsay.mcp.snmp`), `pyproject.toml`, CLI entry `snmp-mcp` | complete |
| T2 | Spike SNMP stack (pysnmp-family vs net-snmp CLI); pin winner + CVE note | complete |
| T3 | Communities YAML load + longest-prefix CIDR match (+ tests) | complete |
| T4 | Host map resolve + first-address DNS (+ tests) | complete |
| T5 | Bundle common MIBs + `--mib-dir` load path | complete |
| T6 | `snmp_get` / `snmp_walk` core (v2c, multi-host, walk cap, truncation) | complete |
| T7 | MCP stdio server wiring (tools + instructions/resources) | complete |
| T8 | CLI flags/env per PRD §7.1.1 | complete |
| T9 | Unit/service tests (fake client + parse); live snmpd demo optional | complete |
| T10 | README: install, config samples, MCP client snippet, demo checklist | complete |
| T11 | Commit working MVP scaffold | complete |
| T12 | Live device demo against real snmp target (principal network) | complete |
| T13 | Easy package install (pipx/uv) + Claude/OpenCode registration docs | complete |
| T14 | Release version 1.0.0 | complete |
| T15 | Branch `feature/pysnmp`: try pure-Python SNMP (pysnmp) instead of net-snmp CLI wrap | complete |
| T16 | pysnmp private/custom MIB compile polish (pysmi edge cases) | pending |
| T17 | Clone-free install: bundle templates + `--init-config` CLI flag | complete |
