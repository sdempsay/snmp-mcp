# Private / enterprise MIBs (Pavlov)

These MIBs are **not** shipped inside the `snmp-mcp` wheel. Point the server at this
directory (or a copy under `~/.config/snmp-mcp/mibs`) with `--mib-dir`.

## Modules

| File | Module | Base OID | Useful names |
|------|--------|----------|--------------|
| `PAVLOV-MIB.txt` | PAVLOV-MIB | `enterprises.29941` | `PAVLOV-MIB::pavlov` |
| `PAVLOV-DOCKER.txt` | PAVLOV-DOCKER | `…29941.1` | `PAVLOV-DOCKER::dockerRunning`, `runningContainers`, … |
| `PAVLOV-BIRD.txt` | PAVLOV-BIRD | `…29941.2` | `PAVLOV-BIRD::birdRunning`, `runningRoutes`, … |
| `PAVLOV-SECURITY.txt` | PAVLOV-SECURITY | `…29941.3` | `PAVLOV-SECURITY::rebootRequired` |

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

Docker = `pavlov.1`, BIRD = `pavlov.2`, security = `pavlov.3`. If a live agent
still publishes BIRD under `pavlov.1`, use numeric OIDs until the agent and MIBs
agree—do not assume names without checking `snmptranslate` / a walk.
