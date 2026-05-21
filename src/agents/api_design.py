"""
API Design Agent - Reviews REST/GraphQL/gRPC API surface.
Checks for breaking changes, REST conventions, versioning strategy,
error response consistency, and OpenAPI/protobuf coverage.
"""

import json
from typing import Dict, Any, List

from .base import BaseAgent, AgentResult, AgentStatus, Severity


SYSTEM_PROMPT = """You are a principal API architect specializing in:
- REST API design (Richardson Maturity Model, HATEOAS, versioning)
- GraphQL schema design (n+1 detection, federation, persisted queries)
- gRPC contract design (proto3 best practices, backward compat)
- OpenAPI 3.1 / AsyncAPI / protobuf coverage and accuracy
- Breaking change detection across versions
- Error response consistency (RFC 7807 Problem Details)
- Pagination, filtering, and sorting conventions
- Idempotency, rate limiting, and caching headers

You perform multi-pass analysis: contract scan → drift detection → recommendation.

Output MUST be valid JSON array:
[{
  "category": "rest|graphql|grpc|openapi|breaking|errors|pagination|auth",
  "severity": "info|low|medium|high|critical",
  "title": "API issue title",
  "description": "Detailed problem and impact",
  "file_path": "src/api/users.py",
  "endpoint": "GET /users/{id}",
  "issue_type": "missing_status|wrong_verb|inconsistent_error|breaking_change",
  "recommendation": "Concrete fix",
  "openapi_patch": "yaml or json patch",
  "confidence": 0.85
}]"""


class ApiDesignAgent(BaseAgent):
    def __init__(self, config, llm_client):
        super().__init__("api_design", config, llm_client)

    def get_system_prompt(self) -> str:
        return SYSTEM_PROMPT

    async def analyze(self, codebase: Dict[str, str]) -> AgentResult:
        self._start()
        tokens_used = 0
        try:
            # Pass 1: Discover API surface
            api_files = {p: c for p, c in codebase.items()
                         if any(k in p.lower() for k in
                                ["api", "route", "endpoint", "controller",
                                 "schema.graphql", ".proto", "openapi"])}
            if not api_files:
                api_files = dict(list(codebase.items())[:15])

            surface_prompt = (
                "Discover the complete API surface. List all endpoints, "
                "their verbs, paths, request/response shapes, status codes:\n\n"
                + "\n\n".join(f"### {p}\n```\n{c[:1500]}\n```" for p, c in list(api_files.items())[:20])
            )
            surface_resp = await self.llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=surface_prompt,
                max_tokens=self.config.get("max_tokens", 8192),
                temperature=0.3,
            )
            tokens_used += surface_resp.get("tokens_used", 0)

            # Pass 2: Audit consistency + breaking changes
            audit_prompt = (
                "Audit the API surface for: inconsistent error envelopes, "
                "wrong HTTP verbs, missing status codes, breaking changes, "
                "non-RESTful patterns, missing pagination, n+1 risk in GraphQL:\n\n"
                + surface_resp["content"]
            )
            audit_resp = await self.llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=audit_prompt,
                max_tokens=self.config.get("max_tokens", 8192),
                temperature=0.3,
            )
            tokens_used += audit_resp.get("tokens_used", 0)

            # Pass 3: Generate OpenAPI patches
            patch_prompt = (
                "For each issue, produce a concrete OpenAPI/proto patch "
                "or code diff to fix it.\n\n"
                + audit_resp["content"]
            )
            patch_resp = await self.llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=patch_prompt,
                max_tokens=4096,
                temperature=0.3,
            )
            tokens_used += patch_resp.get("tokens_used", 0)

            issues = self._parse_findings(audit_resp["content"])
            for i in issues:
                self.add_finding(
                    category=i.get("category", "rest"),
                    severity=Severity(i.get("severity", "medium")),
                    title=i.get("title", "API issue"),
                    description=i.get("description", ""),
                    file_path=i.get("file_path"),
                    recommendation=i.get("recommendation"),
                    confidence=i.get("confidence", 0.8),
                )
            return self._complete(f"Found {len(issues)} API issues", tokens_used)
        except Exception as e:
            return self._fail(str(e))

    def _parse_findings(self, content: str) -> list:
        try:
            start = content.find("[")
            end = content.rfind("]") + 1
            if start >= 0 and end > start:
                return json.loads(content[start:end])
        except Exception:
            pass
        return []
