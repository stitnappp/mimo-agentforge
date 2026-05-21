"""
Database Agent - Schema, query, and migration analysis.
Detects N+1 queries, missing indexes, denormalization issues,
unsafe migrations, and ORM anti-patterns.
"""

import json
from typing import Dict, Any, List

from .base import BaseAgent, AgentResult, AgentStatus, Severity


SYSTEM_PROMPT = """You are a senior database engineer specializing in:
- PostgreSQL/MySQL/MongoDB query optimization
- Index strategy (covering, partial, composite, GIN)
- Schema design and normalization tradeoffs
- Online migration safety (zero-downtime ALTER, backfills)
- ORM anti-patterns (N+1, eager-loading misuse, transaction scope)
- Connection pooling and replica routing
- Query plan analysis (EXPLAIN ANALYZE)

You reason through query patterns ACROSS the codebase to detect issues that
a per-file linter would miss (e.g., this loop calls a query 10K times).

Output MUST be valid JSON array:
[{
  "category": "n_plus_one|missing_index|unsafe_migration|orm_misuse|connection|schema|transaction",
  "severity": "info|low|medium|high|critical",
  "title": "Database issue title",
  "description": "Detailed analysis with query plan reasoning",
  "file_path": "path",
  "line_number": 12,
  "query_or_orm_call": "User.objects.all().select_related(...)",
  "estimated_impact": "10x more queries on hot path /users",
  "recommended_fix": "Add prefetch_related",
  "migration_sql": "CREATE INDEX CONCURRENTLY ...",
  "confidence": 0.85
}]"""


class DatabaseAgent(BaseAgent):
    def __init__(self, config, llm_client):
        super().__init__("database", config, llm_client)

    def get_system_prompt(self) -> str:
        return SYSTEM_PROMPT

    async def analyze(self, codebase: Dict[str, str]) -> AgentResult:
        self._start()
        tokens_used = 0
        try:
            # Pass 1: Find DB-touching code
            db_files = {p: c for p, c in codebase.items()
                        if any(k in c.lower() for k in
                               ["select ", "insert ", "update ", "delete ",
                                "objects.", ".query(", "session.", "knex(",
                                "createindex", "alter table", "create table",
                                "from sqlalchemy", "import psycopg", "mongoose"])}
            if not db_files:
                db_files = dict(list(codebase.items())[:10])

            scan_prompt = (
                "Identify all database operations and group them by "
                "(table, operation, hot path). Flag any pattern that runs "
                "inside a loop or request handler:\n\n"
                + "\n\n".join(f"### {p}\n```\n{c[:1500]}\n```" for p, c in list(db_files.items())[:25])
            )
            scan_resp = await self.llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=scan_prompt,
                max_tokens=self.config.get("max_tokens", 8192),
                temperature=0.3,
            )
            tokens_used += scan_resp.get("tokens_used", 0)

            # Pass 2: Index analysis
            index_prompt = (
                "Given the queries above, propose an index strategy. "
                "For each missing index, estimate query plan improvement "
                "and write the CREATE INDEX statement (use CONCURRENTLY "
                "for Postgres):\n\n"
                + scan_resp["content"]
            )
            index_resp = await self.llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=index_prompt,
                max_tokens=self.config.get("max_tokens", 8192),
                temperature=0.3,
            )
            tokens_used += index_resp.get("tokens_used", 0)

            # Pass 3: Migration safety
            migration_prompt = (
                "Audit any schema migrations in this codebase for "
                "online-safety issues (table-rewrite ALTERs, blocking "
                "operations on large tables, missing default values, "
                "non-concurrent index creation). Produce safe alternatives.\n\n"
                "Return JSON array of findings."
            )
            mig_resp = await self.llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=migration_prompt,
                max_tokens=4096,
                temperature=0.2,
            )
            tokens_used += mig_resp.get("tokens_used", 0)

            issues = self._parse_findings(scan_resp["content"]) + \
                     self._parse_findings(index_resp["content"]) + \
                     self._parse_findings(mig_resp["content"])
            for i in issues:
                self.add_finding(
                    category=i.get("category", "n_plus_one"),
                    severity=Severity(i.get("severity", "medium")),
                    title=i.get("title", "DB issue"),
                    description=i.get("description", ""),
                    file_path=i.get("file_path"),
                    line_number=i.get("line_number"),
                    recommendation=i.get("recommended_fix") or i.get("recommendation"),
                    confidence=i.get("confidence", 0.8),
                )
            return self._complete(f"Found {len(issues)} DB issues", tokens_used)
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
