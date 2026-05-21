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

```mermaid
flowchart TB
    subgraph Input["📥 Input Layer"]
        REPO[Git Repository<br/>Python · TS · Go · Rust]
        DIFF[Commit Diff<br/>file changes]
    end

    subgraph Core["⚙️ Core Engine"]
        ORCH[Orchestrator<br/>asyncio.gather · token budget]
        KB[(Knowledge Base<br/>TF-IDF · 80-line chunks<br/>top-k=8 retrieval)]
    end

    subgraph Agents["🤖 12 Specialized Agents · parallel · 3-pass each"]
        direction LR
        A1[CodeReview<br/>~218K tok]
        A2[Security<br/>~187K tok]
        A3[TestGen<br/>~196K tok]
        A4[Performance<br/>~162K tok]
        A5[Architecture<br/>~134K tok]
        A6[DocGen<br/>~178K tok]
        A7[Refactor<br/>~211K tok]
        A8[Migration<br/>~143K tok]
        A9[ApiDesign<br/>~159K tok]
        A10[Database<br/>~173K tok]
        A11[i18n+a11y<br/>~124K tok]
        A12[Dependencies<br/>~98K tok]
    end

    subgraph Consensus["🧠 Consensus Engine · 4-Round Debate"]
        R1[Round 1<br/>Initial proposals<br/>1.18M tokens]
        R2[Round 2<br/>Peer critique<br/>412K tokens]
        R3[Round 3<br/>Agent revision<br/>387K tokens]
        R4[Round 4<br/>Arbiter synthesis<br/>157K tokens]
        R1 --> R2 --> R3 --> R4
    end

    subgraph Output["📤 Output Layer"]
        REPORT[JSON / Markdown / PDF Report<br/>severity · confidence · evidence]
        DASH[FastAPI + WS Dashboard<br/>real-time progress]
        WATCH[Watcher Daemon<br/>continuous re-analysis]
    end

    REPO --> KB
    DIFF --> ORCH
    ORCH --> A1 & A2 & A3 & A4 & A5 & A6 & A7 & A8 & A9 & A10 & A11 & A12
    KB -.RAG context.-> Agents
    Agents --> R1
    R4 --> REPORT
    R4 --> DASH
    WATCH -.triggers.-> ORCH

    classDef input fill:#1e3a5f,stroke:#3b82f6,color:#fff
    classDef core fill:#581c87,stroke:#a855f7,color:#fff
    classDef agent fill:#0f172a,stroke:#475569,color:#cbd5e1
    classDef consensus fill:#7c2d12,stroke:#fb923c,color:#fff
    classDef output fill:#14532d,stroke:#22c55e,color:#fff
    class REPO,DIFF input
    class ORCH,KB core
    class A1,A2,A3,A4,A5,A6,A7,A8,A9,A10,A11,A12 agent
    class R1,R2,R3,R4 consensus
    class REPORT,DASH,WATCH output
```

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
