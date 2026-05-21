"""Post AgentForge findings as GitHub PR review comments.

Two modes:
  - summary: a single PR comment with severity-grouped findings.
  - inline:  one review comment per finding with file_path/line_number.

Uses the GitHub REST API directly via httpx so the runtime container
doesn't need PyGithub. A GITHUB_TOKEN with `repo` scope is required.
"""
from __future__ import annotations

import os
from dataclasses import asdict
from typing import Iterable, Optional

import httpx

from ..agents.base import Finding, Severity


SEVERITY_EMOJI = {
    Severity.CRITICAL: "🔴",
    Severity.HIGH: "🟠",
    Severity.MEDIUM: "🟡",
    Severity.LOW: "🔵",
    Severity.INFO: "⚪",
}


class GitHubPRReporter:
    def __init__(
        self,
        repo: str,
        pull_number: int,
        token: Optional[str] = None,
        api_base: str = "https://api.github.com",
    ):
        self.repo = repo  # "owner/name"
        self.pull_number = pull_number
        self.token = token or os.environ.get("GITHUB_TOKEN")
        if not self.token:
            raise RuntimeError("GITHUB_TOKEN is required for GitHubPRReporter")
        self.api_base = api_base
        self._headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    async def post_summary(self, findings: Iterable[Finding], total_tokens: int) -> dict:
        """Post one consolidated PR comment with severity-grouped findings."""
        body = self._format_summary(list(findings), total_tokens)
        url = f"{self.api_base}/repos/{self.repo}/issues/{self.pull_number}/comments"
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(url, headers=self._headers, json={"body": body})
            r.raise_for_status()
            return r.json()

    async def post_inline(
        self, findings: Iterable[Finding], commit_sha: str
    ) -> list[dict]:
        """Post one review comment per finding that has file_path + line_number."""
        url = f"{self.api_base}/repos/{self.repo}/pulls/{self.pull_number}/comments"
        results: list[dict] = []
        async with httpx.AsyncClient(timeout=30.0) as client:
            for f in findings:
                if not (f.file_path and f.line_number):
                    continue
                body = self._format_inline(f)
                payload = {
                    "body": body,
                    "commit_id": commit_sha,
                    "path": f.file_path,
                    "line": f.line_number,
                    "side": "RIGHT",
                }
                r = await client.post(url, headers=self._headers, json=payload)
                if r.status_code >= 400:
                    # PR comment posting can fail on lines outside the diff;
                    # we don't want one bad comment to abort the whole post.
                    results.append({"error": r.text, "finding": asdict(f)})
                else:
                    results.append(r.json())
        return results

    @staticmethod
    def _format_inline(f: Finding) -> str:
        emoji = SEVERITY_EMOJI.get(f.severity, "⚪")
        lines = [
            f"### {emoji} {f.severity.value.upper()} · {f.title}",
            f"_Agent: `{f.agent}` · category: `{f.category}` · confidence: {f.confidence:.2f}_",
            "",
            f.description,
        ]
        if f.recommendation:
            lines.extend(["", "**Recommendation:**", f.recommendation])
        lines.append("")
        lines.append("<sub>Posted by AgentForge · powered by Xiaomi MiMo via Hermes Agent</sub>")
        return "\n".join(lines)

    @staticmethod
    def _format_summary(findings: list[Finding], total_tokens: int) -> str:
        groups: dict[Severity, list[Finding]] = {s: [] for s in Severity}
        for f in findings:
            groups[f.severity].append(f)
        out = ["## 🧠 AgentForge Analysis", ""]
        out.append(
            f"**{len(findings)} findings** across {len({f.agent for f in findings})} agents · "
            f"{total_tokens:,} tokens consumed."
        )
        out.append("")
        for sev in (Severity.CRITICAL, Severity.HIGH, Severity.MEDIUM, Severity.LOW, Severity.INFO):
            items = groups[sev]
            if not items:
                continue
            out.append(f"### {SEVERITY_EMOJI[sev]} {sev.value.upper()} ({len(items)})")
            for f in items[:10]:
                loc = f"`{f.file_path}:{f.line_number}`" if f.file_path and f.line_number else ""
                out.append(f"- **{f.title}** {loc} _({f.agent}, {f.confidence:.2f})_")
            if len(items) > 10:
                out.append(f"- _…and {len(items) - 10} more_")
            out.append("")
        out.append("---")
        out.append("<sub>AgentForge · 12 agents · 4-round consensus · powered by MiMo via Hermes Agent</sub>")
        return "\n".join(out)
