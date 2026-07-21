# Bundled MIBs

Place common SNMPv2-MIB / IF-MIB (and related) text MIBs in this directory.

At runtime, snmp-mcp passes this directory to net-snmp (`snmpget` / `snmpwalk`)
with `-M +<dirs> -m ALL`.

Add more MIBs without rebuilding:

```bash
snmp-mcp --communities ... --mib-dir ~/mibs/vendor
```

Or set `SNMP_MCP_MIB_DIR` (path separator list).

## Obtaining standard MIBs

On macOS with Homebrew net-snmp, system MIBs often live under
`/usr/share/snmp/mibs` or the Homebrew prefix. You may copy commonly used files
here, or rely on system MIB paths plus this directory.

Minimum useful set for demos:

- SNMPv2-MIB / SNMPv2-SMI / SNMPv2-TC (as required by imports)
- IF-MIB (and dependencies)

If this directory is empty, numeric OIDs still work; named OIDs need MIBs on the
MIB path (bundled, `--mib-dir`, or system).
