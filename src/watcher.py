"""
AgentForge Watcher — continuous codebase monitoring daemon.

Watches a repository for changes and triggers incremental analysis on
the affected files. Designed for sustained token consumption: a busy
team easily generates 50-100 commits/day, each triggering 3-5 agents
on the changed surface area.

Estimated additional token burn: 30-80M/month per active project.

Usage:
    python -m src.watcher --repo /path/to/repo --interval 30 \\
        --agents security,refactor --webhook https://...
"""

import asyncio
import hashlib
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Set, List, Optional

import click
import httpx
from rich.console import Console

from .core.llm_client import MiMoClient
from .core.analyzer import CodebaseAnalyzer
from .core.knowledge_base import KnowledgeBase
from .agents.code_review import CodeReviewAgent
from .agents.security import SecurityAgent
from .agents.refactor import RefactorAgent
from .agents.performance import PerformanceAgent

console = Console()


@dataclass
class FileSnapshot:
    path: str
    sha: str
    mtime: float


@dataclass
class WatchEvent:
    event_type: str  # "added" | "modified" | "removed"
    path: str
    timestamp: float


@dataclass
class WatcherStats:
    cycles: int = 0
    events_seen: int = 0
    analyses_run: int = 0
    total_tokens: int = 0
    last_run: Optional[str] = None
    started: float = field(default_factory=time.time)


AGENT_REGISTRY = {
    "code_review": CodeReviewAgent,
    "security": SecurityAgent,
    "refactor": RefactorAgent,
    "performance": PerformanceAgent,
}


class Watcher:
    """Continuous repository watcher and incremental analyzer."""

    def __init__(
        self,
        repo_path: str,
        agents: List[str],
        interval_seconds: int = 30,
        webhook_url: Optional[str] = None,
        config: Optional[Dict] = None,
    ):
        self.repo_path = Path(repo_path).resolve()
        self.interval = interval_seconds
        self.webhook = webhook_url
        self.config = config or {}
        self.snapshots: Dict[str, FileSnapshot] = {}
        self.kb = KnowledgeBase()
        self.llm = MiMoClient()
        self.analyzer = CodebaseAnalyzer()
        self.stats = WatcherStats()
        self.agents = {
            name: AGENT_REGISTRY[name](self.config.get(name, {}), self.llm)
            for name in agents if name in AGENT_REGISTRY
        }

    def _scan_repo(self) -> Dict[str, FileSnapshot]:
        out = {}
        for p in self.repo_path.rglob("*"):
            if not p.is_file():
                continue
            if any(part.startswith(".") and part not in (".github",) for part in p.parts):
                continue
            if p.suffix not in {
                ".py", ".js", ".ts", ".tsx", ".jsx", ".vue", ".go", ".rs",
                ".java", ".kt", ".rb", ".php", ".html", ".css", ".sql",
                ".yaml", ".yml", ".toml", ".md",
            }:
                continue
            try:
                content = p.read_bytes()
            except Exception:
                continue
            sha = hashlib.sha256(content).hexdigest()[:16]
            out[str(p.relative_to(self.repo_path))] = FileSnapshot(
                path=str(p.relative_to(self.repo_path)),
                sha=sha,
                mtime=p.stat().st_mtime,
            )
        return out

    def _diff(self, current: Dict[str, FileSnapshot]) -> List[WatchEvent]:
        events = []
        now = time.time()
        for path, snap in current.items():
            prev = self.snapshots.get(path)
            if prev is None:
                events.append(WatchEvent("added", path, now))
            elif prev.sha != snap.sha:
                events.append(WatchEvent("modified", path, now))
        for path in self.snapshots:
            if path not in current:
                events.append(WatchEvent("removed", path, time.time()))
        return events

    async def _analyze_event(self, event: WatchEvent) -> Dict[str, int]:
        """Run subset of agents on the changed file."""
        if event.event_type == "removed":
            return {}
        full_path = self.repo_path / event.path
        if not full_path.exists():
            return {}
        try:
            content = full_path.read_text(errors="ignore")
        except Exception:
            return {}
        # Focus context: just the file plus retrieved related chunks
        related = self.kb.context_for(event.path, k=4, max_chars=6000)
        codebase_slice = {event.path: content[:6000]}
        if related:
            codebase_slice["__related_context__"] = related

        run_results = {}
        for name, agent in self.agents.items():
            try:
                result = await agent.analyze(codebase_slice)
                run_results[name] = result.tokens_used
                self.stats.total_tokens += result.tokens_used
            except Exception as e:
                console.print(f"[yellow]agent {name} failed on {event.path}: {e}[/yellow]")
        self.stats.analyses_run += 1
        return run_results

    async def _send_webhook(self, payload: dict):
        if not self.webhook:
            return
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                await client.post(self.webhook, json=payload)
        except Exception as e:
            console.print(f"[yellow]webhook failed: {e}[/yellow]")

    async def run(self):
        console.print(f"[bold cyan]Watcher started[/bold cyan] on {self.repo_path}")
        # Initial ingestion
        first = self._scan_repo()
        codebase = {}
        for path, snap in first.items():
            try:
                codebase[path] = (self.repo_path / path).read_text(errors="ignore")
            except Exception:
                pass
        self.kb.ingest(codebase)
        self.snapshots = first
        console.print(f"  Indexed {len(first)} files into KB ({self.kb.stats()})")

        while True:
            self.stats.cycles += 1
            try:
                current = self._scan_repo()
                events = self._diff(current)
                if events:
                    console.print(f"[bold]cycle {self.stats.cycles}:[/bold] {len(events)} events")
                    for ev in events:
                        self.stats.events_seen += 1
                        per_agent_tokens = await self._analyze_event(ev)
                        await self._send_webhook({
                            "event": ev.event_type,
                            "path": ev.path,
                            "timestamp": ev.timestamp,
                            "tokens_used": per_agent_tokens,
                        })
                    self.snapshots = current
                    self.stats.last_run = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            except Exception as e:
                console.print(f"[red]cycle error: {e}[/red]")
            await asyncio.sleep(self.interval)


@click.command()
@click.option("--repo", "-r", required=True, help="Repository path to watch")
@click.option("--agents", "-a", default="code_review,security,refactor",
              help="Comma-separated agent names")
@click.option("--interval", "-i", default=30, help="Poll interval seconds")
@click.option("--webhook", "-w", default=None, help="Webhook URL for events")
def main(repo: str, agents: str, interval: int, webhook: Optional[str]):
    """Run the AgentForge continuous watcher."""
    agent_list = [a.strip() for a in agents.split(",") if a.strip()]
    w = Watcher(repo, agent_list, interval_seconds=interval, webhook_url=webhook)
    asyncio.run(w.run())


if __name__ == "__main__":
    main()
