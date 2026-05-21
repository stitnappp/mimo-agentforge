"""Read AgentForge JSON reports and post a summary review on a GitHub PR.

Used by the GitHub Actions workflow. Picks the most recent JSON in the
reports directory and turns it into a single PR comment.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from src.agents.base import Finding, Severity
from src.integrations.github_pr import GitHubPRReporter


def _load_findings(report_path: Path) -> tuple[list[Finding], int]:
    data = json.loads(report_path.read_text())
    findings: list[Finding] = []
    for agent_name, ar in (data.get("agent_results") or {}).items():
        for f in ar.get("findings") or []:
            try:
                sev = Severity(f.get("severity", "info"))
            except ValueError:
                sev = Severity.INFO
            findings.append(
                Finding(
                    agent=f.get("agent") or agent_name,
                    category=f.get("category") or "general",
                    severity=sev,
                    title=f.get("title") or "(no title)",
                    description=f.get("description") or "",
                    file_path=f.get("file_path"),
                    line_number=f.get("line_number"),
                    code_snippet=f.get("code_snippet"),
                    recommendation=f.get("recommendation"),
                    confidence=float(f.get("confidence") or 0.8),
                )
            )
    total_tokens = int(data.get("total_tokens") or 0)
    return findings, total_tokens


def _pick_latest(reports_dir: Path) -> Path | None:
    candidates = sorted(reports_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0] if candidates else None


async def _async_main(repo: str, pr: int, reports: Path) -> int:
    latest = _pick_latest(reports)
    if not latest:
        print(f"No JSON reports found under {reports}; skipping PR comment.")
        return 0
    print(f"Using report: {latest}")
    findings, total = _load_findings(latest)
    reporter = GitHubPRReporter(repo=repo, pull_number=pr)
    res = await reporter.post_summary(findings, total_tokens=total)
    print(f"Posted PR comment id={res.get('id')} html_url={res.get('html_url')}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--repo", required=True, help="owner/name")
    p.add_argument("--pr", required=True, type=int)
    p.add_argument("--reports", required=True, type=Path)
    args = p.parse_args()
    if not os.environ.get("GITHUB_TOKEN"):
        print("GITHUB_TOKEN missing; skipping.")
        return 0
    return asyncio.run(_async_main(args.repo, args.pr, args.reports))


if __name__ == "__main__":
    sys.exit(main())
