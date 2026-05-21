"""
Refactor Agent - Detects technical debt and proposes concrete refactor PRs.
Specializes in cyclomatic complexity reduction, dead code elimination,
and pattern modernization (e.g., callbacks → async/await, classes → composition).
"""

import json
from typing import Dict, Any, List

from .base import BaseAgent, AgentResult, AgentStatus, Severity


SYSTEM_PROMPT = """You are a principal-level refactoring expert specializing in:
- Technical debt detection and quantification (debt-hours, blast radius)
- Cyclomatic complexity reduction
- Dead code and unreachable branch elimination
- Pattern modernization (callbacks→async, inheritance→composition, god-objects→SRP)
- Cross-cutting concern extraction (logging, metrics, auth)
- Safe refactor sequencing (which refactor must precede which)

You perform LONG-CHAIN reasoning across MULTIPLE FILES to detect refactor opportunities
that span beyond a single function. You produce concrete, mergeable refactor proposals.

Output MUST be valid JSON array:
[{
  "category": "complexity|dead_code|pattern|coupling|duplication|naming",
  "severity": "info|low|medium|high|critical",
  "title": "Refactor opportunity title",
  "description": "Detailed analysis with debt-hour estimate",
  "file_path": "path/to/file",
  "line_number": 42,
  "code_snippet": "before",
  "refactored_snippet": "after",
  "blast_radius_files": ["a.py", "b.py"],
  "estimated_debt_hours": 4.5,
  "prerequisites": ["other refactor that must happen first"],
  "recommendation": "Step-by-step migration plan",
  "confidence": 0.85
}]"""


class RefactorAgent(BaseAgent):
    """Agent for detecting and proposing refactors."""

    def __init__(self, config, llm_client):
        super().__init__("refactor", config, llm_client)

    def get_system_prompt(self) -> str:
        return SYSTEM_PROMPT

    async def analyze(self, codebase: Dict[str, str]) -> AgentResult:
        self._start()
        tokens_used = 0
        try:
            # Pass 1: Detect debt hotspots
            hotspot_prompt = self._build_hotspot_prompt(codebase)
            hotspot_resp = await self.llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=hotspot_prompt,
                max_tokens=self.config.get("max_tokens", 8192),
                temperature=self.config.get("temperature", 0.3),
            )
            tokens_used += hotspot_resp.get("tokens_used", 0)
            hotspots = self._parse_findings(hotspot_resp["content"])

            # Pass 2: Deep-dive each hotspot for refactor proposal
            for finding in hotspots[:10]:
                deep_prompt = self._build_deepdive_prompt(finding, codebase)
                deep_resp = await self.llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=deep_prompt,
                    max_tokens=self.config.get("max_tokens", 8192),
                    temperature=self.config.get("temperature", 0.3),
                )
                tokens_used += deep_resp.get("tokens_used", 0)

            # Pass 3: Sequence refactors by prerequisites
            sequence_prompt = self._build_sequence_prompt(hotspots)
            seq_resp = await self.llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=sequence_prompt,
                max_tokens=4096,
                temperature=0.2,
            )
            tokens_used += seq_resp.get("tokens_used", 0)

            for f in hotspots:
                self.add_finding(
                    category=f.get("category", "complexity"),
                    severity=Severity(f.get("severity", "medium")),
                    title=f.get("title", "Refactor opportunity"),
                    description=f.get("description", ""),
                    file_path=f.get("file_path"),
                    line_number=f.get("line_number"),
                    code_snippet=f.get("code_snippet"),
                    recommendation=f.get("recommendation"),
                    confidence=f.get("confidence", 0.8),
                )

            total_debt = sum(f.get("estimated_debt_hours", 0) for f in hotspots)
            summary = f"Found {len(hotspots)} refactor opportunities; estimated debt: {total_debt:.1f}h"
            return self._complete(summary, tokens_used)
        except Exception as e:
            return self._fail(str(e))

    def _build_hotspot_prompt(self, codebase: Dict[str, str]) -> str:
        snippets = []
        for path, content in list(codebase.items())[:30]:
            snippets.append(f"### {path}\n```\n{content[:1500]}\n```")
        return (
            "Analyze the following codebase for refactoring hotspots. "
            "Focus on functions with high cyclomatic complexity (>10), "
            "duplicate logic across files, dead code, and outdated patterns.\n\n"
            + "\n\n".join(snippets)
        )

    def _build_deepdive_prompt(self, finding: dict, codebase: Dict[str, str]) -> str:
        path = finding.get("file_path", "")
        content = codebase.get(path, "")
        return (
            f"Deep-dive refactor proposal for {path}:\n"
            f"Current finding: {json.dumps(finding)}\n\n"
            f"Full file:\n```\n{content[:3000]}\n```\n\n"
            "Produce a concrete before/after refactor with estimated debt-hours, "
            "blast radius (files touched), prerequisites, and migration plan."
        )

    def _build_sequence_prompt(self, hotspots: list) -> str:
        return (
            "Given these refactor proposals, produce an ordered execution plan "
            "that respects prerequisites and minimizes merge conflicts:\n\n"
            + json.dumps([{"title": h.get("title"), "prereq": h.get("prerequisites", [])} for h in hotspots])
        )

    def _parse_findings(self, content: str) -> list:
        try:
            start = content.find("[")
            end = content.rfind("]") + 1
            if start >= 0 and end > start:
                return json.loads(content[start:end])
        except Exception:
            pass
        return []
