"""snmp-mcp: stdio MCP server for SNMPv2c read-only queries.

:package: org.dempsay.mcp.snmp
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("snmp-mcp")
except PackageNotFoundError:
    __version__ = "0.0.0+unknown"
