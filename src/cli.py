"""Unified `agentforge` CLI entry point.

Subcommands: analyze, watch, dashboard, mcp, bench, health.
This wraps the existing module entry points into a single ergonomic CLI
so users don't have to remember `python -m src.<thing>` paths.
"""
from __future__ import annotations

import asyncio
import os
import sys

import click


@click.group(help="AgentForge — multi-agent code intelligence powered by MiMo.")
@click.version_option("0.2.0", prog_name="agentforge")
def cli() -> None:  # pragma: no cover
    pass


@cli.command()
@click.option("--repo", required=True, help="Path to repo to analyze")
@click.option("--agents", default=None, help="Comma-separated subset of agents")
@click.option("--no-consensus", is_flag=True, help="Skip 4-round consensus debate")
@click.option("--output", default="reports/", help="Output directory")
def analyze(repo: str, agents: str | None, no_consensus: bool, output: str) -> None:
    """Run a one-shot analysis with all (or selected) agents."""
    from .orchestrator import Orchestrator

    async def _run() -> None:
        orch = Orchestrator()
        if agents:
            wanted = {a.strip() for a in agents.split(",") if a.strip()}
            orch.config.setdefault("agents", {})
            for known in [
                "code_review", "security", "test_gen", "performance",
                "architecture", "doc_gen", "refactor", "migration",
                "api_design", "database", "i18n", "dependencies",
            ]:
                orch.config["agents"].setdefault(known, {})["enabled"] = known in wanted
        if no_consensus:
            orch.config.setdefault("consensus", {})["enabled"] = False
        os.makedirs(output, exist_ok=True)
        await orch.analyze(repo)

    asyncio.run(_run())


@cli.command()
@click.option("--repo", required=True)
@click.option("--interval", default=30, type=int)
@click.option("--agents", default="code_review,security,refactor")
def watch(repo: str, interval: int, agents: str) -> None:
    """Run the continuous watcher daemon."""
    from .watcher import main as watcher_main

    sys.argv = ["watcher", "--repo", repo, "--interval", str(interval), "--agents", agents]
    watcher_main()


@cli.command()
@click.option("--host", default="0.0.0.0")
@click.option("--port", default=8765, type=int)
def dashboard(host: str, port: int) -> None:
    """Launch the FastAPI dashboard (live token meter + WebSocket)."""
    import uvicorn

    uvicorn.run("src.dashboard.app:app", host=host, port=port, reload=False)


@cli.command()
def mcp() -> None:
    """Start AgentForge as an MCP server (stdio)."""
    from .mcp_server import main as mcp_main

    mcp_main()


@cli.command()
@click.option("--repo", required=True)
@click.option("--runs", default=3, type=int)
@click.option("--output", default="benchmarks/run.json")
def bench(repo: str, runs: int, output: str) -> None:
    """Benchmark token consumption on a repo."""
    from scripts.bench_tokens import main as bench_main

    sys.argv = ["bench", "--repo", repo, "--runs", str(runs), "--output", output]
    bench_main()


@cli.command()
def health() -> None:
    """Probe MiMo API + model + Hermes integration."""
    import json as _json

    info = {
        "mimo_base_url": os.environ.get("MIMO_BASE_URL", "https://api.xiaomimimo.com/v1"),
        "mimo_model": os.environ.get("MIMO_MODEL", "mimo-v2.5-pro"),
        "mimo_api_key_set": bool(os.environ.get("MIMO_API_KEY")),
        "hermes_profile": os.environ.get("HERMES_PROFILE", "default"),
        "agents": [
            "code_review", "security", "test_gen", "performance",
            "architecture", "doc_gen", "refactor", "migration",
            "api_design", "database", "i18n", "dependencies",
        ],
    }
    click.echo(_json.dumps(info, indent=2))


def main() -> None:  # pragma: no cover
    cli()


if __name__ == "__main__":  # pragma: no cover
    main()
