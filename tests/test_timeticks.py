"""TimeTicks parsing and formatting."""

from __future__ import annotations

from org.dempsay.mcp.snmp.snmp_client_netsnmp import _parse_output
from org.dempsay.mcp.snmp.snmp_types import format_timeticks_centiseconds


def test_format_timeticks() -> None:
    # 1 day + 7h 32m 27.72s → 1*86400 + 7*3600 + 32*60 + 27 = 113547 seconds
    # * 100 = 11354700 centiseconds (+ fraction ignored in format)
    assert format_timeticks_centiseconds(11354772) == "1 day(s), 07:32:27"


def test_parse_oqt_timeticks_raw() -> None:
    out = "HOST-RESOURCES-MIB::hrSystemUptime.0 = 11354772\n"
    vbs = _parse_output(out)
    assert len(vbs) == 1
    assert vbs[0].value == "11354772"
    assert vbs[0].type_name == "TimeTicks"
    assert vbs[0].display == "1 day(s), 07:32:27"


def test_parse_does_not_eat_days_as_type() -> None:
    # Old bug: type="1" value="7:32:27" when using d:h:m:s form
    out = "HOST-RESOURCES-MIB::hrSystemUptime.0 = 1:7:32:27.72\n"
    vbs = _parse_output(out)
    assert vbs[0].type_name is None or vbs[0].type_name != "1"
    assert vbs[0].value.startswith("1:")
