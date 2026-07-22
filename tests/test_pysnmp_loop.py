"""pysnmp must work when an asyncio loop is already running (FastMCP case)."""

from __future__ import annotations

import asyncio

import pytest

from org.dempsay.mcp.snmp.snmp_client_pysnmp import _run_coro


def test_run_coro_without_running_loop() -> None:
    async def add() -> int:
        return 1 + 1

    assert _run_coro(add()) == 2


def test_run_coro_with_running_loop() -> None:
    async def add() -> int:
        await asyncio.sleep(0)
        return 3

    async def outer() -> int:
        # Nested: running loop + sync call into _run_coro (as FastMCP tools do)
        return _run_coro(add())

    assert asyncio.run(outer()) == 3
