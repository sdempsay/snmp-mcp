"""CLI entrypoint for snmp-mcp."""

from __future__ import annotations

import argparse
import os
import sys
from importlib import resources
from pathlib import Path

_TEMPLATE_FILES = (
    ("communities.yaml.example", "communities.yaml"),
    ("hosts.yaml.example", "hosts.yaml"),
    ("claude_desktop_config.snippet.json", "claude_desktop_config.snippet.json"),
    ("opencode.mcp.snippet.json", "opencode.mcp.snippet.json"),
    ("agents/network-discovery.md", "agents/network-discovery.md"),
)


def _env_path(name: str) -> Path | None:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return None
    return Path(raw).expanduser()


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return int(raw)


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return float(raw)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="snmp-mcp",
        description="stdio MCP server for SNMPv2c get/walk (read-only).",
    )
    parser.add_argument(
        "--communities",
        type=Path,
        default=_env_path("SNMP_MCP_COMMUNITIES"),
        help="YAML file of CIDR → community rules (or SNMP_MCP_COMMUNITIES)",
    )
    parser.add_argument(
        "--hosts",
        type=Path,
        default=_env_path("SNMP_MCP_HOSTS"),
        help="Optional YAML friendly-name → address map (or SNMP_MCP_HOSTS)",
    )
    parser.add_argument(
        "--mib-dir",
        action="append",
        default=[],
        dest="mib_dirs",
        help="Extra MIB directory (repeatable; or SNMP_MCP_MIB_DIR path list)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=_env_float("SNMP_MCP_TIMEOUT", 3.0),
        help="Per-request SNMP timeout seconds (default 3)",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=_env_int("SNMP_MCP_RETRIES", 1),
        help="SNMP retries after timeout (default 1)",
    )
    parser.add_argument(
        "--max-walk-results",
        type=int,
        default=_env_int("SNMP_MCP_MAX_WALK_RESULTS", 1000),
        help="Default walk row cap (default 1000)",
    )
    parser.add_argument(
        "--log-level",
        default=os.environ.get("SNMP_MCP_LOG_LEVEL", "WARNING"),
        help="stderr log level (default WARNING)",
    )
    parser.add_argument(
        "--backend",
        default=None,
        choices=("pysnmp", "netsnmp"),
        help=(
            "SNMP engine: netsnmp (default when snmpget/walk on PATH) or pysnmp "
            "(or SNMP_MCP_BACKEND)"
        ),
    )
    parser.add_argument(
        "--init-config",
        action="store_true",
        help="Write bundled example config templates into the config directory and exit",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="With --init-config, overwrite existing files",
    )
    return parser


def _config_dir() -> Path:
    xdg = _env_path("XDG_CONFIG_HOME")
    base = xdg if xdg is not None else Path.home() / ".config"
    return base / "snmp-mcp"


def _init_config(force: bool) -> None:
    config_dir = _config_dir()
    templates = resources.files("org.dempsay.mcp.snmp").joinpath("templates")
    for source_name, dest_name in _TEMPLATE_FILES:
        dest = config_dir / dest_name
        if dest.exists() and not force:
            print(f"skipped (already exists): {dest}")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        content = templates.joinpath(*source_name.split("/")).read_text(encoding="utf-8")
        dest.write_text(content, encoding="utf-8")
        if dest_name == "communities.yaml":
            os.chmod(dest, 0o600)
        print(f"written: {dest}")


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.init_config:
        _init_config(force=args.force)
        return

    if args.communities is None:
        parser.error("--communities is required (or set SNMP_MCP_COMMUNITIES)")

    communities_path = Path(args.communities).expanduser()
    if not communities_path.is_file():
        print(f"error: communities file not found: {communities_path}", file=sys.stderr)
        sys.exit(2)

    mib_dirs: list[Path] = [Path(p).expanduser() for p in args.mib_dirs]
    env_mib = os.environ.get("SNMP_MCP_MIB_DIR")
    if env_mib:
        for part in env_mib.split(os.pathsep):
            if part.strip():
                mib_dirs.append(Path(part).expanduser())

    # Convenience: personal enterprise MIBs without extra flags.
    default_user_mibs = Path.home() / ".config" / "snmp-mcp" / "mibs"
    if default_user_mibs.is_dir() and default_user_mibs not in mib_dirs:
        mib_dirs.append(default_user_mibs)

    hosts_path: Path | None = None
    if args.hosts is not None:
        hosts_path = Path(args.hosts).expanduser()
        if not hosts_path.is_file():
            print(f"error: hosts file not found: {hosts_path}", file=sys.stderr)
            sys.exit(2)

    # Late import keeps --help fast and avoids circular import during tests.
    from org.dempsay.mcp.snmp.server import run_server

    run_server(
        communities_path=communities_path,
        hosts_path=hosts_path,
        mib_dirs=mib_dirs,
        timeout=args.timeout,
        retries=args.retries,
        max_walk_results=args.max_walk_results,
        log_level=args.log_level,
        backend=args.backend,
    )


if __name__ == "__main__":
    main()
