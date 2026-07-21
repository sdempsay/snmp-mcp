"""Shared SNMP result types (backend-agnostic)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SnmpVarbind:
    """One OID/value pair from get or walk.

    For TimeTicks, ``value`` is hundredths of a second (integer string) and
    ``display`` is a human-readable duration when available.
    """

    oid: str
    value: str
    type_name: str | None = None
    display: str | None = None


@dataclass(frozen=True)
class SnmpHostResult:
    """Per-host SNMP outcome."""

    host: str
    address: str
    ok: bool
    varbinds: tuple[SnmpVarbind, ...] = ()
    error: str | None = None
    truncated: bool = False


def format_timeticks_centiseconds(centiseconds: int) -> str:
    """Format SNMP TimeTicks (1/100 s) as a human duration string."""
    if centiseconds < 0:
        centiseconds = 0
    total_seconds = centiseconds // 100
    days, rem = divmod(total_seconds, 86_400)
    hours, rem = divmod(rem, 3_600)
    minutes, seconds = divmod(rem, 60)
    if days:
        return f"{days} day(s), {hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def enrich_timeticks_varbind(vb: SnmpVarbind) -> SnmpVarbind:
    """If value looks like raw TimeTicks centiseconds, set type/display."""
    text = vb.value.strip()
    if not text.isdigit():
        return vb
    # Only treat as TimeTicks when type says so, or OID name suggests uptime
    type_name = (vb.type_name or "").lower()
    oid_l = vb.oid.lower()
    looks_uptime = "uptime" in oid_l or "timeticks" in type_name or type_name in (
        "timeticks",
        "ticks",
    )
    if type_name and type_name not in ("timeticks", "ticks", "gauge32", "counter32", "integer", "integer32"):
        # Explicit non-tick type from pretty printer (STRING etc.) — leave alone
        if type_name not in ("",):
            if type_name[0:1].isalpha() and type_name not in ("timeticks", "ticks"):
                # Keep integers that are not uptime OIDs as-is (e.g. sysServices)
                if not looks_uptime:
                    return vb
    if not looks_uptime and type_name not in ("timeticks", "ticks"):
        # Raw integer OID without uptime in name — leave as-is
        return vb
    cs = int(text)
    return SnmpVarbind(
        oid=vb.oid,
        value=text,
        type_name="TimeTicks",
        display=format_timeticks_centiseconds(cs),
    )
