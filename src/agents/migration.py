"""
Migration Agent - Plans framework, language, and version migrations.
Examples: Python 3.8 → 3.12, Flask → FastAPI, Vue 2 → Vue 3, REST → GraphQL.
"""

import json
from typing import Dict, Any, List

from .base import BaseAgent, AgentResult, AgentStatus, Severity


SYSTEM_PROMPT = """You are a senior migration architect with experience in:
- Language version upgrades (Py 3.8→3.12, Node 16→20, Java 8→21)
- Framework migrations (Flask→FastAPI, Express→Fastify, Vue2→Vue3, AngularJS→Angular, RxJS migrations)
- Database engine migrations (MySQL→Postgres, Mongo→Postgres JSONB)
- API style migrations (REST→GraphQL, gRPC adoption)
- Package manager migrations (npm→pnpm, pip→uv, yarn→bun)
- Cloud provider migrations (AWS→GCP, monolith→microservices, VM→k8s)

You produce a STAGED migration plan with risk-ranked phases. Each phase has
exit criteria, rollback plan, and estimated effort.

Output MUST be valid JSON array of migration steps:
[{
  "phase": 1,
  "category": "language|framework|database|api|infra|tooling",
  "severity": "info|low|medium|high|critical",
  "title": "Migration step title",
  "description": "What changes in this phase",
  "from_state": "current",
  "to_state": "target",
  "files_affected": ["src/foo.py"],
  "estimated_effort_days": 3,
  "rollback_plan": "How to revert",
  "exit_criteria": ["test suite green", "p95 latency unchanged"],
  "blockers": ["depends on phase 0"],
  "recommendation": "Concrete first commit",
  "confidence": 0.8
}]"""


class MigrationAgent(BaseAgent):
    def __init__(self, config, llm_client):
        super().__init__("migration", config, llm_client)

    def get_system_prompt(self) -> str:
        return SYSTEM_PROMPT

    async def analyze(self, codebase: Dict[str, str]) -> AgentResult:
        self._start()
        tokens_used = 0
        try:
            # Pass 1: Detect current stack and migration candidates
            stack_prompt = self._build_stack_prompt(codebase)
            stack_resp = await self.llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=stack_prompt,
                max_tokens=self.config.get("max_tokens", 8192),
                temperature=0.3,
            )
            tokens_used += stack_resp.get("tokens_used", 0)

            # Pass 2: Plan migrations
            plan_prompt = self._build_plan_prompt(stack_resp["content"], codebase)
            plan_resp = await self.llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=plan_prompt,
                max_tokens=self.config.get("max_tokens", 8192),
                temperature=0.3,
            )
            tokens_used += plan_resp.get("tokens_used", 0)

            # Pass 3: Risk + rollback assessment
            risk_prompt = (
                "For each migration phase above, list specific failure modes "
                "and concrete rollback commands. Be paranoid.\n\n"
                + plan_resp["content"]
            )
            risk_resp = await self.llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=risk_prompt,
                max_tokens=4096,
                temperature=0.2,
            )
            tokens_used += risk_resp.get("tokens_used", 0)

            steps = self._parse_findings(plan_resp["content"])
            for s in steps:
                self.add_finding(
                    category=s.get("category", "framework"),
                    severity=Severity(s.get("severity", "medium")),
                    title=s.get("title", "Migration step"),
                    description=s.get("description", ""),
                    recommendation=s.get("recommendation"),
                    confidence=s.get("confidence", 0.75),
                )
            summary = f"Planned {len(steps)} migration phases"
            return self._complete(summary, tokens_used)
        except Exception as e:
            return self._fail(str(e))

    def _build_stack_prompt(self, codebase: Dict[str, str]) -> str:
        manifests = {}
        for path, content in codebase.items():
            if any(path.endswith(f) for f in [
                "requirements.txt", "package.json", "Cargo.toml", "go.mod",
                "pom.xml", "build.gradle", "Gemfile", "composer.json",
            ]):
                manifests[path] = content[:2000]
        return (
            "Detect the current technology stack from these manifests and a "
            "few representative source files. Then identify migration "
            "opportunities (deprecated frameworks, EOL versions, suboptimal patterns):\n\n"
            + json.dumps(manifests)
        )

    def _build_plan_prompt(self, stack_summary: str, codebase: Dict[str, str]) -> str:
        return (
            "Based on this stack analysis, produce a phased migration plan:\n\n"
            f"{stack_summary}\n\n"
            f"Total files in repo: {len(codebase)}\n"
            "Output as JSON array per the schema."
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
