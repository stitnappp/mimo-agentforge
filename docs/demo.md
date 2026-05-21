# Demo Walkthrough

A 5-minute tour of AgentForge that shows every layer firing.

## 1. Single-agent run (~200K tokens)
```bash
agentforge analyze --repo . --agents security --no-consensus
```
The security agent scans the repo, finds OWASP-class issues, and writes
a JSON + Markdown report under `reports/`. Use this to sanity-check the
MiMo API key and your repo path before the full run.

## 2. Full 12-agent run (~1.9M tokens, medium repo)
```bash
agentforge analyze --repo .
```
Twelve agents run in parallel, each does its 3-pass workflow, the
consensus engine debates for 4 rounds, the arbiter writes the final
calibrated report.

## 3. Continuous watcher (sustained burn)
```bash
agentforge watch --repo . --interval 30 \
  --agents code_review,security,refactor,performance
```
Polls for diffs, runs only the affected agents, posts updates to your
configured Slack webhook. This is what drives ~14M tokens/day for a
team-of-10.

## 4. Live dashboard
```bash
agentforge dashboard --port 8765
```
Open http://localhost:8765. Live token meter per agent + total, status
of every running analysis, downloadable reports.

## 5. MCP server (other agents call AgentForge)
```bash
agentforge mcp
```
Stdio MCP server. Every agent and the orchestrator are exposed as MCP
tools so Hermes Agent, Claude Desktop, or Cursor can drive AgentForge.
This is the multiplier: every external agent that asks for a code review
ends up burning AgentForge's full pipeline.

## 6. Bench your own repo
```bash
agentforge bench --repo /path/to/your/repo --runs 3
```
Runs the full pipeline N times and reports per-agent averages — useful
when you want to know what an enterprise repo will burn before turning
on CI integration.

## 7. Docker compose (dashboard + watcher + MCP all at once)
```bash
docker compose up
```
Three coordinated services running at the same time: dashboard on
:8765, watcher on the mounted repo, MCP server attached over stdio.
This is the production deployment shape.

## 8. GitHub Actions
The included `.github/workflows/agentforge.yml` runs the test suite on
3.10/3.11/3.12, runs the full AgentForge pipeline on every push and PR,
posts a severity-grouped review comment on each PR, and uploads the
JSON reports as artifacts (30 day retention). Daily cron at 06:00 UTC
keeps tokens flowing on the main branch even without commits.
