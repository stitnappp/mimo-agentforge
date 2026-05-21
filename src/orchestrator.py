"""
AgentForge Orchestrator - Main orchestration engine.
Coordinates multiple specialized agents for comprehensive code analysis.
"""

import asyncio
import json
import os
import sys
import time
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field, asdict
from datetime import datetime

import click
import yaml
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.live import Live
from rich.layout import Layout
from rich.text import Text

from .core.llm_client import MiMoClient
from .core.analyzer import CodebaseAnalyzer
from .core.reporter import ReportGenerator
from .core.knowledge_base import KnowledgeBase
from .consensus import ConsensusEngine
from .agents.code_review import CodeReviewAgent
from .agents.security import SecurityAgent
from .agents.test_gen import TestGenAgent
from .agents.performance import PerformanceAgent
from .agents.architecture import ArchitectureAgent
from .agents.doc_gen import DocGenAgent
from .agents.refactor import RefactorAgent
from .agents.migration import MigrationAgent
from .agents.api_design import ApiDesignAgent
from .agents.database import DatabaseAgent
from .agents.i18n import I18nAgent

console = Console()

from .agents.dependencies import DependencyAgent
HAS_DEP_AGENT = True


@dataclass
class AnalysisReport:
    """Complete analysis report from all agents."""
    repo_name: str
    repo_path: str
    timestamp: str
    duration_seconds: float
    total_tokens: int
    agent_results: Dict[str, Any] = field(default_factory=dict)
    summary: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class Orchestrator:
    """
    Main orchestration engine that coordinates multiple AI agents
    for comprehensive codebase analysis.
    
    Workflow:
    1. Ingest codebase (parse files, build AST)
    2. Dispatch agents in parallel with relevant code
    3. Collect and correlate findings
    4. Generate comprehensive report
    """
    
    def __init__(self, config_path: str = "config/agents.yaml"):
        self.config = self._load_config(config_path)
        self.llm = MiMoClient()
        self.analyzer = CodebaseAnalyzer()
        self.reporter = ReportGenerator()
        self.agents = {}
        self._init_agents()
    
    def _load_config(self, path: str) -> Dict[str, Any]:
        """Load agent configuration."""
        config_file = Path(path)
        if config_file.exists():
            with open(config_file) as f:
                return yaml.safe_load(f)
        return {"agents": {}, "global": {}}
    
    def _init_agents(self):
        """Initialize all enabled agents."""
        agent_classes = {
            "code_review": CodeReviewAgent,
            "security": SecurityAgent,
            "test_gen": TestGenAgent,
            "performance": PerformanceAgent,
            "architecture": ArchitectureAgent,
            "doc_gen": DocGenAgent,
            "refactor": RefactorAgent,
            "migration": MigrationAgent,
            "api_design": ApiDesignAgent,
            "database": DatabaseAgent,
            "i18n": I18nAgent,
        }

        if HAS_DEP_AGENT:
            agent_classes["dependencies"] = DependencyAgent  # type: ignore[name-defined]

        for name, cls in agent_classes.items():
            agent_config = self.config.get("agents", {}).get(name, {})
            if agent_config.get("enabled", True):
                self.agents[name] = cls(agent_config, self.llm)
                console.print(f"  [green]✓[/green] {name} agent initialized")

        # Optional consensus + KB layers
        self.kb = KnowledgeBase()
        self.consensus = ConsensusEngine(self.llm)
    
    async def analyze(
        self,
        repo_path: str,
        agents_to_run: Optional[List[str]] = None,
    ) -> AnalysisReport:
        """
        Run comprehensive analysis on a codebase.
        
        Args:
            repo_path: Path to the repository
            agents_to_run: List of agent names to run (None = all)
        
        Returns:
            AnalysisReport with all findings
        """
        start_time = time.time()
        repo_name = Path(repo_path).name
        
        console.print(Panel(
            f"[bold cyan]AgentForge Analysis[/bold cyan]\n"
            f"Repository: {repo_name}\n"
            f"Path: {repo_path}\n"
            f"Agents: {len(self.agents)}",
            title="🚀 Starting Analysis",
        ))
        
        # Phase 1: Ingest codebase
        console.print("\n[bold]Phase 1:[/bold] Ingesting codebase...")
        codebase = self.analyzer.ingest(repo_path)
        console.print(f"  Found {len(codebase)} files to analyze")
        
        # Phase 2: Run agents
        active_agents = {
            name: agent for name, agent in self.agents.items()
            if agents_to_run is None or name in agents_to_run
        }
        
        console.print(f"\n[bold]Phase 2:[/bold] Running {len(active_agents)} agents...")
        
        results = {}
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console,
        ) as progress:
            tasks = {}
            for name in active_agents:
                tasks[name] = progress.add_task(
                    f"[cyan]{name}[/cyan]",
                    total=100,
                )
            
            # Run agents concurrently
            async def run_agent(name, agent):
                try:
                    progress.update(tasks[name], advance=10, description=f"[cyan]{name}[/cyan] scanning...")
                    result = await agent.analyze(codebase)
                    progress.update(tasks[name], completed=100, description=f"[green]{name}[/green] ✓")
                    return name, result
                except Exception as e:
                    progress.update(tasks[name], completed=100, description=f"[red]{name}[/red] ✗")
                    return name, None
            
            # Run all agents concurrently
            agent_tasks = [
                run_agent(name, agent)
                for name, agent in active_agents.items()
            ]
            
            completed = await asyncio.gather(*agent_tasks, return_exceptions=True)
            
            for item in completed:
                if isinstance(item, Exception):
                    console.print(f"  [red]Agent failed: {item}[/red]")
                elif item is not None:
                    name, result = item
                    if result:
                        results[name] = result
        
        # Phase 3: Generate report
        console.print("\n[bold]Phase 3:[/bold] Generating report...")
        
        duration = time.time() - start_time
        total_tokens = self.llm.usage.total_tokens
        
        report = AnalysisReport(
            repo_name=repo_name,
            repo_path=repo_path,
            timestamp=datetime.now().isoformat(),
            duration_seconds=duration,
            total_tokens=total_tokens,
            agent_results={name: {
                "status": r.status.value,
                "findings_count": len(r.findings),
                "tokens_used": r.tokens_used,
                "duration": r.duration_seconds,
                "summary": r.summary,
            } for name, r in results.items()},
            summary=self._generate_summary(results),
        )
        
        # Display results
        self._display_results(report, results)
        
        # Save report
        report_path = self.reporter.save(report)
        console.print(f"\n[bold green]Report saved to:[/bold green] {report_path}")
        console.print(f"[bold cyan]Total tokens consumed:[/bold cyan] {total_tokens:,}")
        
        return report
    
    def _generate_summary(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate high-level summary from all agent results."""
        total_findings = 0
        severity_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}
        
        for name, result in results.items():
            if result and result.findings:
                total_findings += len(result.findings)
                for f in result.findings:
                    severity_counts[f.severity.value] = severity_counts.get(f.severity.value, 0) + 1
        
        return {
            "total_findings": total_findings,
            "severity_distribution": severity_counts,
            "agents_run": len(results),
            "health_score": max(0, 100 - (severity_counts["critical"] * 20) - (severity_counts["high"] * 10) - (severity_counts["medium"] * 3)),
        }
    
    def _display_results(self, report: AnalysisReport, results: Dict[str, Any]):
        """Display analysis results in a rich table."""
        # Agent results table
        table = Table(title="📊 Analysis Results", show_header=True, header_style="bold magenta")
        table.add_column("Agent", style="cyan")
        table.add_column("Status")
        table.add_column("Findings", justify="right")
        table.add_column("Tokens", justify="right")
        table.add_column("Duration", justify="right")
        
        for name, result in results.items():
            if result:
                status = "[green]✓[/green]" if result.status.value == "completed" else "[red]✗[/red]"
                table.add_row(
                    name,
                    status,
                    str(len(result.findings)),
                    f"{result.tokens_used:,}",
                    f"{result.duration_seconds:.1f}s",
                )
        
        console.print(table)
        
        # Summary panel
        summary = report.summary
        health = summary.get("health_score", 0)
        health_color = "green" if health >= 70 else "yellow" if health >= 40 else "red"
        
        console.print(Panel(
            f"[bold {health_color}]Health Score: {health}/100[/bold {health_color}]\n\n"
            f"Total Findings: {summary.get('total_findings', 0)}\n"
            f"  🔴 Critical: {summary.get('severity_distribution', {}).get('critical', 0)}\n"
            f"  🟠 High: {summary.get('severity_distribution', {}).get('high', 0)}\n"
            f"  🟡 Medium: {summary.get('severity_distribution', {}).get('medium', 0)}\n"
            f"  🔵 Low: {summary.get('severity_distribution', {}).get('low', 0)}\n"
            f"  ⚪ Info: {summary.get('severity_distribution', {}).get('info', 0)}",
            title="📋 Summary",
        ))


@click.command()
@click.option("--repo", "-r", required=True, help="Path to repository")
@click.option("--agents", "-a", default="all", help="Comma-separated agent names or 'all'")
@click.option("--config", "-c", default="config/agents.yaml", help="Config file path")
@click.option("--output", "-o", default="./reports", help="Report output directory")
def main(repo: str, agents: str, config: str, output: str):
    """AgentForge - Multi-Agent Code Intelligence Platform"""
    agents_list = None if agents == "all" else agents.split(",")
    
    orchestrator = Orchestrator(config_path=config)
    report = asyncio.run(orchestrator.analyze(repo, agents_list))
    
    # Print token consumption summary
    console.print(f"\n[bold]💰 Token Consumption Summary:[/bold]")
    console.print(f"  Total tokens: {report.total_tokens:,}")
    console.print(f"  Duration: {report.duration_seconds:.1f}s")


if __name__ == "__main__":
    main()
