# Versioning

snmp-mcp uses Maven-style versioning mapped to PEP 440.

## Scheme

Maven-style qualifiers are mapped to PEP 440 as follows:

| Maven-style | PEP 440 |
|---|---|
| `1.1.0-SNAPSHOT` | `1.1.0.dev0` |
| `1.1.0-alpha-1` | `1.1.0a1` |
| `1.1.0-beta-1` | `1.1.0b1` |
| `1.1.0-rc-1` | `1.1.0rc1` |
| `1.1.0-sp1` | `1.1.0.post1` |

## Rules

- Master carries a dev version. For example, after the `v1.1.0` release, the
  next dev version on master is `1.1.1.dev0` (i.e. `1.1.1-SNAPSHOT`).
- Release tags are immutable: once a tag such as `v1.1.0` is pushed, it is
  never moved, edited, or re-pushed.
- Release builds derive their version from the pushed tag: the leading `v` is
  stripped from `GITHUB_REF_NAME` and `pyproject.toml`'s version is set to that
  value before building (see `.github/workflows/release.yml`).
- The runtime `__version__` is derived from the installed distribution metadata
  (`importlib.metadata`), falling back to `0.0.0+unknown` when the package is
  not installed.
