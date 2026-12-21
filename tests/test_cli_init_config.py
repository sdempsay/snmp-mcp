"""Tests for --init-config template installation."""

from __future__ import annotations

import os
import stat
from importlib import resources
from pathlib import Path

from org.dempsay.mcp.snmp.cli import main

_EXPECTED_FILES = {
    "communities.yaml": "communities.yaml.example",
    "hosts.yaml": "hosts.yaml.example",
    "claude_desktop_config.snippet.json": "claude_desktop_config.snippet.json",
    "opencode.mcp.snippet.json": "opencode.mcp.snippet.json",
    "agents/network-discovery.md": "agents/network-discovery.md",
}


def _template_bytes(name: str) -> bytes:
    path = resources.files("org.dempsay.mcp.snmp").joinpath(
        "templates", *name.split("/")
    )
    return path.read_bytes()


def test_bundled_templates_are_readable() -> None:
    for template_name in _EXPECTED_FILES.values():
        assert _template_bytes(template_name)


def test_init_config_writes_files_with_xdg(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    xdg = tmp_path / "xdg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))

    main(["--init-config"])

    out = capsys.readouterr().out
    config_dir = xdg / "snmp-mcp"
    for dest_name, template_name in _EXPECTED_FILES.items():
        dest = config_dir / dest_name
        assert dest.is_file()
        assert dest.read_bytes() == _template_bytes(template_name)
        assert f"written: {dest}" in out


def test_init_config_defaults_to_home_config(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    home = tmp_path / "home"
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setenv("HOME", str(home))

    main(["--init-config"])

    config_dir = home / ".config" / "snmp-mcp"
    for dest_name in _EXPECTED_FILES:
        assert (config_dir / dest_name).is_file()
    assert "written:" in capsys.readouterr().out


def test_init_config_skips_existing_files(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    xdg = tmp_path / "xdg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    config_dir = xdg / "snmp-mcp"

    main(["--init-config"])
    capsys.readouterr()
    communities = config_dir / "communities.yaml"
    communities.write_text("custom: true\n", encoding="utf-8")

    main(["--init-config"])

    out = capsys.readouterr().out
    assert communities.read_text(encoding="utf-8") == "custom: true\n"
    for dest_name in _EXPECTED_FILES:
        assert f"skipped (already exists): {config_dir / dest_name}" in out


def test_init_config_force_overwrites(tmp_path: Path, monkeypatch, capsys) -> None:
    xdg = tmp_path / "xdg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    config_dir = xdg / "snmp-mcp"
    config_dir.mkdir(parents=True)
    communities = config_dir / "communities.yaml"
    communities.write_text("custom: true\n", encoding="utf-8")

    main(["--init-config", "--force"])

    out = capsys.readouterr().out
    assert communities.read_bytes() == _template_bytes("communities.yaml.example")
    assert f"written: {communities}" in out
    assert "skipped" not in out


def _mode(path: Path) -> int:
    return stat.S_IMODE(os.stat(path).st_mode)


def test_init_config_communities_yaml_mode_600(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    config_dir = tmp_path / "xdg" / "snmp-mcp"
    communities = config_dir / "communities.yaml"

    main(["--init-config"])
    assert _mode(communities) == 0o600

    # A --force rewrite (from a pre-existing permissive file) must also be 600.
    os.chmod(communities, 0o644)
    communities.write_text("custom: true\n", encoding="utf-8")
    main(["--init-config", "--force"])
    assert _mode(communities) == 0o600
