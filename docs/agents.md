# Agent Catalog

The 12 specialized agents in AgentForge. Each runs a 3-pass workflow
(scan → deep-dive → synthesize) and emits structured JSON findings.

## 🔍 Code Review Agent
- **Domain:** code quality, anti-patterns, naming, complexity, maintainability
- **Token budget:** ~218K/run
- **Output schema:** `{category, severity, title, description, file_path, line_number, code_snippet, recommendation}`
- **Distinctive trait:** detects subtle anti-patterns by reasoning about
  *intent*, not just AST shape (e.g., loop that's really a fold).

## 🔒 Security Audit Agent
- **Domain:** OWASP Top 10, secret detection, CWE mapping, injection,
  authn/authz flaws, data exposure, crypto weakness.
- **Token budget:** ~187K/run
- **CWE mapping:** every finding cites a CWE ID where applicable.
- **False-positive defense:** flags `confidence < 0.7` for context-heavy
  findings; arbiter resolves these.

## 🧪 Test Generation Agent
- **Domain:** unit, integration, edge case, mock generation
- **Frameworks:** pytest, unittest, jest, vitest, go test, rspec
- **Token budget:** ~196K/run
- **Output:** runnable test files with proper imports + fixtures.

## ⚡ Performance Agent
- **Domain:** time/space complexity, hot-path detection, async opportunities,
  caching, memory leaks.
- **Token budget:** ~162K/run
- **Distinctive trait:** reasons about complexity *across files* (e.g.,
  "this O(n) loop calls a function that itself loops over the same data").

## 🏛 Architecture Agent
- **Domain:** design patterns, coupling, modularity, scalability,
  separation of concerns.
- **Token budget:** ~134K/run
- **Output:** module dependency graph + violations of declared
  boundaries.

## 📝 Documentation Agent
- **Domain:** README, API docs, inline comments, architecture docs.
- **Token budget:** ~178K/run
- **Output formats:** Markdown, RST, JSDoc, docstring.
- **Distinctive trait:** detects documentation drift (docs say X, code
  does Y) and proposes the correct text.

## ♻ Refactor Agent
- **Domain:** technical debt, complexity reduction, dead code, pattern
  modernization, duplication.
- **Token budget:** ~211K/run
- **Output:** before/after snippets + estimated debt-hours +
  prerequisites.

## 🚀 Migration Agent
- **Domain:** language version upgrades, framework migrations, DB
  engine swaps, API style migrations.
- **Token budget:** ~143K/run
- **Output:** phased plan with exit criteria and rollback per phase.

## 🔌 API Design Agent
- **Domain:** REST conventions, GraphQL n+1, OpenAPI/proto coverage,
  breaking change detection, error envelope consistency.
- **Token budget:** ~159K/run
- **Output:** OpenAPI/proto patches, endpoint-level findings.

## 🗄 Database Agent
- **Domain:** N+1, missing indexes, unsafe migrations, ORM misuse,
  connection pooling, transaction scope.
- **Token budget:** ~173K/run
- **Output:** safe migration SQL (uses `CREATE INDEX CONCURRENTLY`
  on Postgres, online-safe ALTER patterns).

## 🌐 i18n + a11y Agent
- **Domain:** hardcoded strings, locale-aware formatting,
  WCAG 2.2 AA compliance, ARIA gaps, RTL safety, CLDR pluralization.
- **Token budget:** ~124K/run
- **Output:** every finding cites the exact WCAG criterion violated.

## 📦 Dependencies Agent
- **Domain:** license compliance, CVE database, outdated packages,
  unused deps, version conflicts.
- **Token budget:** ~98K/run
- **Output:** lockfile-aware patches; respects monorepo boundaries.

## Adding Your Own Agent

```python
from src.agents.base import BaseAgent, Severity

SYSTEM_PROMPT = """..."""

class MyCustomAgent(BaseAgent):
    def __init__(self, config, llm_client):
        super().__init__("my_custom", config, llm_client)

    def get_system_prompt(self) -> str:
        return SYSTEM_PROMPT

    async def analyze(self, codebase):
        self._start()
        # ...your 3-pass workflow...
        return self._complete("done", tokens_used)
```

Then register in `src/orchestrator.py:_init_agents` and add a config
block in `config/agents.yaml`.
