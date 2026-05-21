"""Tests for the MCP server descriptor and dispatch routing.

These tests don't actually start an MCP transport — they verify that
the tool descriptors are well-formed and the dispatch table routes
to the right code paths. Real protocol tests live in CI.
"""
from __future__ import annotations

import asyncio
import json

import pytest

from src.mcp_server import (
    AGENT_NAMES,
    TOOL_DESCRIPTORS,
    _health,
    dispatch_tool,
)


def test_descriptors_have_full_agent_coverage():
    names = {d["name"] for d in TOOL_DESCRIPTORS}
    expected = {f"agentforge.{a}" for a in AGENT_NAMES} | {
        "agentforge.analyze",
        "agentforge.health",
    }
    assert expected.issubset(names)


def test_descriptors_have_input_schema():
    for d in TOOL_DESCRIPTORS:
        assert "name" in d
        assert "description" in d
        assert "input_schema" in d
        assert d["input_schema"]["type"] == "object"


def test_descriptors_json_serializable():
    json.dumps(TOOL_DESCRIPTORS)


@pytest.mark.asyncio
async def test_health_returns_expected_keys():
    info = await _health()
    assert info["ok"] is True
    assert "model" in info
    assert "agents" in info
    assert len(info["agents"]) == 12


@pytest.mark.asyncio
async def test_dispatch_unknown_tool_raises():
    with pytest.raises(ValueError):
        await dispatch_tool("agentforge.nope", {})


@pytest.mark.asyncio
async def test_dispatch_health_works():
    info = await dispatch_tool("agentforge.health", {})
    assert info["ok"] is True
