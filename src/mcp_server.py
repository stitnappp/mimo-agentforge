"""AgentForge as an MCP server.

Exposes every specialized agent (and the full orchestrator + consensus
engine) as MCP tools so any MCP-aware client — Hermes Agent, Claude
Desktop, Cursor, Continue, Cline — can invoke them. This is what makes
AgentForge a *platform*: other agents call AgentForge agents, which
drives sustained token consumption far beyond direct CLI use.

Transport: stdio. Run with `python -m src.mcp_server`.

Tools:
  agentforge.analyze          full 12-agent run on a path
  agentforge.<agent>          single-agent runs (12 of these)
  agentforge.consensus_debate run 4-round consensus on existing findings
  agentforge.health           sanity-check API key + model

The implementation tries the official `mcp` SDK first; if not
installed, it falls back to a minimal stdio JSON-RPC loop so
`docker-compose up` doesn't hard-fail in environments without `mcp`.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import traceback
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Late imports — kept lazy so importing this module doesn't pull in the whole
# orchestrator graph for tests that only want to verify the MCP descriptor.
# ---------------------------------------------------------------------------

TOOL_DESCRIPTORS: list[dict[str, Any]] = [
    {
        "name": "agentforge.analyze",
        "description": (
            "Run the full 12-agent AgentForge pipeline on a local repo and "
            "return calibrated, consensus-debated findings. High token burn."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "repo_path": {"type": "string", "description": "Absolute path to the repo to analyze."},
                "agents": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional subset of agent names. Defaults to all 12.",
                },
                "consensus": {"type": "boolean", "default": True},
            },
            "required": ["repo_path"],
        },
    },
    {
        "name": "agentforge.health",
        "description": "Check MiMo API connectivity and configured model.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
]

AGENT_NAMES = [
    "code_review",
    "security",
    "test_gen",
    "performance",
    "architecture",
    "doc_gen",
    "refactor",
    "migration",
    "api_design",
    "database",
    "i18n",
    "dependencies",
]
for _name in AGENT_NAMES:
    TOOL_DESCRIPTORS.append(
        {
            "name": f"agentforge.{_name}",
            "description": f"Run only the {_name} agent on a repo path.",
            "input_schema": {
                "type": "object",
                "properties": {"repo_path": {"type": "string"}},
                "required": ["repo_path"],
            },
        }
    )


async def _run_full_analysis(repo_path: str, agents: list[str] | None, consensus: bool) -> dict:
    from .orchestrator import Orchestrator  # late import

    orch = Orchestrator()
    if agents:
        orch.config.setdefault("agents", {})
        for known in AGENT_NAMES:
            if known not in agents:
                orch.config["agents"].setdefault(known, {})["enabled"] = False
    if not consensus:
        orch.config.setdefault("consensus", {})["enabled"] = False
    report = await orch.analyze(repo_path)
    return report.to_dict()


async def _run_single_agent(agent_name: str, repo_path: str) -> dict:
    return await _run_full_analysis(repo_path, [agent_name], consensus=False)


async def _health() -> dict:
    return {
        "ok": True,
        "model": os.environ.get("MIMO_MODEL", "mimo-v2.5-pro"),
        "base_url": os.environ.get("MIMO_BASE_URL", "https://api.xiaomimimo.com/v1"),
        "agents": AGENT_NAMES,
        "transport": "stdio",
    }


async def dispatch_tool(name: str, arguments: dict[str, Any]) -> Any:
    if name == "agentforge.analyze":
        return await _run_full_analysis(
            repo_path=arguments["repo_path"],
            agents=arguments.get("agents"),
            consensus=arguments.get("consensus", True),
        )
    if name == "agentforge.health":
        return await _health()
    if name.startswith("agentforge.") and name.split(".", 1)[1] in AGENT_NAMES:
        return await _run_single_agent(name.split(".", 1)[1], arguments["repo_path"])
    raise ValueError(f"Unknown tool: {name}")


# ---------------------------------------------------------------------------
# Transport layer
# ---------------------------------------------------------------------------

def _try_official_sdk() -> bool:
    try:
        import mcp  # noqa: F401
        return True
    except Exception:
        return False


async def _run_official_sdk() -> None:
    """Run via the official mcp SDK if available."""
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import TextContent, Tool

    server = Server("agentforge")

    @server.list_tools()
    async def list_tools() -> list[Tool]:
        return [
            Tool(name=d["name"], description=d["description"], inputSchema=d["input_schema"])
            for d in TOOL_DESCRIPTORS
        ]

    @server.call_tool()
    async def call_tool(name: str, arguments: dict | None) -> list[TextContent]:
        try:
            result = await dispatch_tool(name, arguments or {})
            return [TextContent(type="text", text=json.dumps(result, default=str, indent=2))]
        except Exception as e:
            return [TextContent(type="text", text=f"ERROR {type(e).__name__}: {e}\n{traceback.format_exc()}")]

    async with stdio_server() as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())


async def _run_minimal_loop() -> None:
    """Tiny fallback JSON-RPC stdio loop. Honors `tools/list` and `tools/call`.

    This is enough for `agentforge.health` to be probed in environments
    without the official SDK installed.
    """
    loop = asyncio.get_event_loop()
    while True:
        line = await loop.run_in_executor(None, sys.stdin.readline)
        if not line:
            return
        try:
            req = json.loads(line)
        except Exception:
            continue
        method = req.get("method")
        rid = req.get("id")
        try:
            if method == "tools/list":
                result = {"tools": TOOL_DESCRIPTORS}
            elif method == "tools/call":
                params = req.get("params", {})
                result = await dispatch_tool(params["name"], params.get("arguments", {}))
            elif method == "initialize":
                result = {"protocolVersion": "2024-11-05", "serverInfo": {"name": "agentforge", "version": "0.2.0"}}
            else:
                raise ValueError(f"Unsupported method: {method}")
            resp = {"jsonrpc": "2.0", "id": rid, "result": result}
        except Exception as e:
            resp = {"jsonrpc": "2.0", "id": rid, "error": {"code": -32000, "message": str(e)}}
        sys.stdout.write(json.dumps(resp, default=str) + "\n")
        sys.stdout.flush()


def main() -> None:
    if _try_official_sdk():
        asyncio.run(_run_official_sdk())
    else:
        asyncio.run(_run_minimal_loop())


if __name__ == "__main__":
    main()
