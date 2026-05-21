"""
Token Consumption Benchmark Tool.

Measures real per-agent and per-debate token consumption against a target
codebase, producing a calibrated estimate for monthly burn.

Usage:
    python -m scripts.bench_tokens --repo /path/to/repo --runs 3
"""

import asyncio
import json
import os
import sys
import time
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.orchestrator import Orchestrator  # noqa: E402

console = Console()


@click.command()
@click.option("--repo", "-r", required=True, help="Repository path to analyze")
@click.option("--runs", "-n", default=1, help="Number of runs (averages results)")
@click.option("--config", "-c", default="config/agents.yaml")
@click.option("--output", "-o", default="benchmarks/results.json")
def main(repo: str, runs: int, config: str, output: str):
    """Run a token-consumption benchmark."""
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    results = []

    for i in range(runs):
        console.print(f"\n[bold cyan]Run {i + 1}/{runs}[/bold cyan]")
        orchestrator = Orchestrator(config_path=config)
        start = time.time()
        report = asyncio.run(orchestrator.analyze(repo))
        duration = time.time() - start

        per_agent = {
            name: {
                "tokens": data["tokens_used"],
                "findings": data["findings_count"],
                "duration_s": data["duration"],
            }
            for name, data in report.agent_results.items()
        }
        results.append({
            "run": i + 1,
            "total_tokens": report.total_tokens,
            "duration_s": duration,
            "per_agent": per_agent,
            "summary": report.summary,
        })

    # Aggregate
    avg_total = sum(r["total_tokens"] for r in results) / len(results)
    avg_duration = sum(r["duration_s"] for r in results) / len(results)

    table = Table(title="📊 Token Consumption Benchmark", show_header=True, header_style="bold magenta")
    table.add_column("Metric")
    table.add_column("Value", justify="right")

    table.add_row("Total runs", str(len(results)))
    table.add_row("Avg tokens/run", f"{avg_total:,.0f}")
    table.add_row("Avg duration", f"{avg_duration:.1f}s")
    table.add_row("Projected daily (4 runs)", f"{avg_total * 4:,.0f}")
    table.add_row("Projected monthly (~120 runs)", f"{avg_total * 120:,.0f}")

    console.print(table)

    output_data = {
        "repo": repo,
        "config": config,
        "runs": results,
        "aggregate": {
            "avg_tokens_per_run": avg_total,
            "avg_duration_s": avg_duration,
            "projected_daily_tokens": avg_total * 4,
            "projected_monthly_tokens": avg_total * 120,
        },
    }
    with open(output, "w") as f:
        json.dump(output_data, f, indent=2)
    console.print(f"\n[bold green]Results saved to:[/bold green] {output}")


if __name__ == "__main__":
    main()
