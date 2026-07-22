# Private / enterprise MIBs (Pavlov)

These MIBs are **not** shipped inside the `snmp-mcp` wheel. Point the server at this
directory (or a copy under `~/.config/snmp-mcp/mibs`) with `--mib-dir`.

## Modules

| File | Module | Base OID | Useful names |
|------|--------|----------|--------------|
| `PAVLOV-MIB.txt` | PAVLOV-MIB | `enterprises.29941` | `PAVLOV-MIB::pavlov` |
| `PAVLOV-DOCKER.txt` | PAVLOV-DOCKER | `…29941.1` | `PAVLOV-DOCKER::dockerRunning`, `runningContainers`, … |
| `PAVLOV-BIRD.txt` | PAVLOV-BIRD | `…29941.2` | `PAVLOV-BIRD::birdRunning`, `runningRoutes`, … |
| `PAVLOV-SECURITY.txt` | PAVLOV-SECURITY | `…29941.3` | `rebootRequired`, `osVersionId`, `osPrettyName`, `osId` |

net-snmp expects **module name ≈ file basename** and prefers `.txt`. Keep the
`.txt` files; the older `.mib` copies (if present) were inconsistent module headers.

## Use with snmp-mcp

```bash
snmp-mcp \
  --communities ~/.config/snmp-mcp/communities.yaml \
  --mib-dir /path/to/snmp-mcp/private-mibs
```

Or install a personal copy:

```bash
mkdir -p ~/.config/snmp-mcp/mibs
cp private-mibs/*.txt ~/.config/snmp-mcp/mibs/
# snmp-mcp auto-loads ~/.config/snmp-mcp/mibs when present
```

## OpenCode

Add `--mib-dir` and the absolute path to this folder (or `~/.config/snmp-mcp/mibs`)
in the `command` array.

## Note on OID layout

Docker = `pavlov.1`, BIRD = `pavlov.2`, security = `pavlov.3`.

### Pass-script scalars: **no `.0` instance**

On hosts using snmpd `pass` (e.g. `DockerStats`, `OSStats`), values are often
registered as **bare leaves**, not standard scalar instances:

| Object | Works | Does **not** work (No Such Instance) |
|--------|--------|--------------------------------------|
| reboot required | `1.3.6.1.4.1.29941.3.1` | `…3.1.0` |
| **osVersionId** | **`1.3.6.1.4.1.29941.3.2`** | `…3.2.0` |
| **osPrettyName** | **`1.3.6.1.4.1.29941.3.3`** | `…3.3.0` |
| **osId** | **`1.3.6.1.4.1.29941.3.4`** | `…3.4.0` |
| docker running | `1.3.6.1.4.1.29941.1.1` | `…1.1.0` |

**rebootRequired** values: `0` = not required, `1` = reboot required.  
**osVersionId** / **osPrettyName**: from `/etc/os-release` via `OSStats` pass script (see `examples/OSStats`).

Prefer **snmp_get** on leaf OIDs.
