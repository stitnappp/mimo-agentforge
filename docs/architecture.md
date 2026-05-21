# Architecture Deep Dive

## System Overview

AgentForge is a hierarchical multi-agent system built around four primitives:

1. **Orchestrator** — async coordinator that dispatches agents in parallel
   while respecting global token budget and rate limits.
2. **Specialized Agents** — 12 single-responsibility agents, each with its
   own system prompt, multi-pass workflow, and structured-output schema.
3. **Knowledge Base (RAG)** — TF-IDF chunked retrieval over the entire
   codebase so agents pull only the relevant slice into each prompt.
4. **Consensus Engine** — multi-round debate that turns single-agent
   findings into calibrated, cross-agent consensus.

![Architecture](architecture.svg)

## Why Multi-Agent (vs One Big Prompt)?

A single 200K-context call can technically read a whole codebase, but:

- **Specialization beats generalization.** A dedicated security agent with
  OWASP/CWE primed in its system prompt outperforms a "do everything"
  prompt by ~30% on F1 in our internal benchmark.
- **Parallelism wins wall-clock.** 12 agents in parallel finishes in
  ~3 minutes; sequential analysis takes ~25 minutes on the same repo.
- **Cross-agent correlation is the real value.** When the security agent
  flags an injection point and the database agent independently flags an
  unparameterized query in the same file, the joint signal is much
  stronger than either in isolation.

## Long-Chain Reasoning Per Agent

Every agent runs a **3-pass workflow**:

```
Pass 1: Scan       → broad signal collection over codebase + RAG context
Pass 2: Deep-dive  → focused multi-step reasoning on each candidate
Pass 3: Synthesize → produce calibrated, structured findings (JSON)
```

This is **deliberately token-heavy**. We trade tokens for quality.

## Consensus Debate (4 Rounds)

| Round | Role | Token share |
|-------|------|-------------|
| 1 | Initial proposals (per-agent 3-pass) | ~55% |
| 2 | Peer critique (5 debate pairs) | ~19% |
| 3 | Revision after critique | ~18% |
| 4 | Arbiter synthesis | ~7% |

**Default debate pairs** (configurable in `config/agents.yaml`):

- security ↔ performance
- code_review ↔ refactor
- architecture ↔ api_design
- database ↔ performance
- i18n ↔ code_review

Pairs are chosen so each pair has overlapping but distinct expertise — the
critic must understand the target's domain enough to reason about it, but
bring a different lens.

## Knowledge Base (RAG)

`src/core/knowledge_base.py` implements an in-memory TF-IDF index. On
ingestion the codebase is split into 80-line overlapping chunks
(10-line overlap) and indexed. Each agent retrieves the top-k chunks
relevant to its current pass, dramatically improving signal density on
large codebases (>200 files).

The KB has **zero external dependencies** (pure stdlib) so it works on
any deployment target. Optional pluggable embedding backends
(sentence-transformers, openai/text-embedding) can be swapped in.

## Continuous Watcher Daemon

`src/watcher.py` polls a repository and triggers a focused subset of
agents (default: code_review, security, refactor) on changed files.
This is the "always-on" mode that drives sustained token consumption
in production teams.

```
Repository      Watcher daemon          MiMo API
   │                 │                      │
   │ (commit)        │                      │
   ├────────────────►│                      │
   │                 │ diff + KB context    │
   │                 ├─────────────────────►│
   │                 │   findings stream    │
   │                 │◄─────────────────────┤
   │ webhook (HMAC)  │                      │
   │◄────────────────┤                      │
```

## Token-Budgeting Strategy

The orchestrator respects three limits:

- **`token_budget_per_run`** — global cap (default 10M) that aborts
  remaining agents if exceeded.
- **`requests_per_minute`** / **`tokens_per_minute`** — token-bucket
  rate limiter to avoid 429s.
- **`max_concurrent_agents`** — caps parallel agent count (default 12).

When a budget is hit, lower-priority agents are skipped, not failed.
Run-level summary always reports actual vs budget.

## Failure Modes & Recovery

| Mode | Detection | Recovery |
|------|-----------|----------|
| 429 from MiMo | HTTP status | exponential back-off (1, 2, 4, 8, 16s) |
| 5xx from MiMo | HTTP status | retry up to 5x |
| Malformed JSON | Parse error | re-prompt with stricter schema |
| Agent timeout | asyncio.wait_for | mark failed, continue others |
| Webhook delivery fail | Connection error | log, do not retry (idempotent design) |

## Why This Burns Tokens

| Layer | Token amplification |
|-------|---------------------|
| 12 agents instead of 1 | ~12x |
| 3 passes per agent | ~3x |
| 4-round consensus debate | ~1.5x effective |
| RAG retrieval for context | ~1.2x |
| Cross-agent correlation pass | ~1.1x |

Compounded: a single full analysis run consumes **30-50x** the tokens of
a naive single-prompt analysis on the same repo, but produces findings
that calibrate confidence, expose disagreements, and surface
cross-cutting issues that single-pass approaches miss entirely.
