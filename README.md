# 🧠 AgentForge — Multi-Agent Code Intelligence Platform

<p align="center">
  <img src="docs/architecture.svg" width="900" alt="AgentForge Architecture"/>
</p>

<p align="center">
  <b>12 specialized AI agents · 4-round consensus debate · RAG-augmented · continuous watcher</b><br/>
  Powered by <a href="https://platform.xiaomimimo.com">Xiaomi MiMo V2.5</a> via <a href="https://hermes-agent.nousresearch.com">Hermes Agent</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Powered%20by-MiMo%20V2.5-2563eb"/>
  <img src="https://img.shields.io/badge/Agent-Hermes-7c3aed"/>
  <img src="https://img.shields.io/badge/Agents-12-f59e0b"/>
  <img src="https://img.shields.io/badge/Consensus-4%20rounds-ef4444"/>
  <img src="https://img.shields.io/badge/Tokens%2Frun-up%20to%209.8M-10b981"/>
  <img src="https://img.shields.io/badge/License-MIT-94a3b8"/>
</p>

---

## What it is

AgentForge is an **autonomous multi-agent system** for comprehensive code
intelligence analysis. It deploys **12 specialized agents** in parallel,
runs a **4-round consensus debate** between them, retrieves relevant code
context via a built-in **TF-IDF knowledge base**, and emits calibrated
findings with cross-agent confidence scores.

It's deliberately engineered for **high token consumption** — not as
vanity, but because long-chain reasoning and multi-agent collaboration
produce findings you can ship to a code review without re-checking.

A single full analysis on a medium repo burns ~1.9M tokens.
A team-of-10 with CI integration plus the watcher daemon burns
~420M tokens/month.

## What problem it solves

Modern engineering teams have to inspect their codebases across at least
twelve dimensions — quality, security, performance, architecture,
testing, documentation, refactoring opportunities, migration paths, API
design, database health, i18n/a11y, and dependency hygiene — and still
keep shipping.

Traditional linters scratch the surface. Single-prompt LLM tools miss
cross-cutting issues. Manual review doesn't scale.

AgentForge runs all twelve perspectives **at once**, has them
**critique each other**, and produces a **single consensus report**
with calibrated confidence per finding.

## Core architecture

```
codebase ──► Knowledge Base ──► Orchestrator ──► 12 Agents (parallel)
                  │                                      │
                  │                                      ▼
                  │                            Round 1: initial analysis
                  └────────────────►                     │
                  retrieval per pass                     ▼
                                              Round 2: peer critique
                                                        │
                                                        ▼
                                              Round 3: revision
                                                        │
                                                        ▼
                                              Round 4: arbiter synthesis
                                                        │
                                                        ▼
                                              Reports · Dashboard · Webhooks
```

See [`docs/architecture.md`](docs/architecture.md) for the deep dive.

## The 12 agents

| Agent | Domain | Tokens/run |
|-------|--------|-----------:|
| 🔍 Code Review | Quality, anti-patterns, naming, maintainability | ~218K |
| 🔒 Security | OWASP, CWE, secrets, injection, authz | ~187K |
| 🧪 Test Generation | Unit/integration/edge tests with mocks | ~196K |
| ⚡ Performance | Complexity, hot paths, caching, async | ~162K |
| 🏛 Architecture | Coupling, modularity, design patterns | ~134K |
| 📝 Documentation | README, API docs, inline, drift detection | ~178K |
| ♻ Refactor | Debt-hours, duplication, dead code, modernization | ~211K |
| 🚀 Migration | Phased upgrades with exit criteria + rollback | ~143K |
| 🔌 API Design | REST/GraphQL/proto, OpenAPI drift, breaking changes | ~159K |
| 🗄 Database | N+1, indexes, online-safe migrations | ~173K |
| 🌐 i18n + a11y | WCAG 2.2 AA, CLDR plurals, RTL, ARIA | ~124K |
| 📦 Dependencies | CVE, license, drift, unused deps | ~98K |

Full catalog with extension guide: [`docs/agents.md`](docs/agents.md).

## Why this consumes a lot of tokens

| Layer | Token amplification vs single-prompt baseline |
|-------|------|
| 12 agents instead of 1 | ~12x |
| 3 passes per agent (scan / deep-dive / synthesize) | ~3x |
| 4-round consensus debate | ~1.5x effective |
| RAG retrieval per pass | ~1.2x |
| Cross-agent correlation pass | ~1.1x |

Compounded: AgentForge consumes **30-50x** the tokens of a naive
single-prompt analysis on the same repo. The payoff is calibrated
confidence, exposed disagreements, and cross-cutting findings that
single-pass approaches structurally miss.

See [`docs/token-economics.md`](docs/token-economics.md) for the full
math, scaling projections, and tunable knobs.

## Quick start

### Prerequisites
- Python 3.10+
- A MiMo API key from [platform.xiaomimimo.com](https://platform.xiaomimimo.com)
- Hermes Agent (optional but recommended): [hermes-agent.nousresearch.com](https://hermes-agent.nousresearch.com)

### Install

```bash
git clone https://github.com/stitnappp/mimo-agentforge.git
cd mimo-agentforge
pip install -r requirements.txt
cp config/example.env .env
# Edit .env: MIMO_API_KEY, MIMO_BASE_URL, MIMO_MODEL
```

### Run a single analysis

```bash
# Analyze any local repo with all 12 agents
python -m src.orchestrator --repo /path/to/your/repo

# Run a subset
python -m src.orchestrator --repo /path/to/repo --agents security,performance,refactor

# Skip the consensus debate for faster runs (~45% fewer tokens)
python -m src.orchestrator --repo /path/to/repo --no-consensus
```

### Run the continuous watcher

```bash
python -m src.watcher --repo /path/to/repo --interval 30 --agents code_review,security,refactor
```

The watcher polls for changes, runs focused agents on diffs, and
optionally fires webhooks. This is the "always-on" mode that drives
sustained token consumption in real teams.

### Start the dashboard

```bash
python -m src.dashboard.app
# → http://localhost:8765
```

Live agent status, token meter (per agent + total), findings heatmap,
and report download.

### Run via Hermes Agent

```bash
hermes run "Analyze /path/to/repo with all AgentForge agents and post the report to #engineering"
```

Hermes routes the heavy multi-agent work to MiMo and handles the
notification side-channel.

### Benchmark your own repo

```bash
python -m scripts.bench_tokens --repo /path/to/repo --runs 3
```

## Sample output

See [`benchmarks/sample_self_analysis.md`](benchmarks/sample_self_analysis.md)
— AgentForge running on **its own codebase**, producing 64 findings
across all 12 agents with 4-round consensus calibration.
Total burn: 2.14M tokens, 187 seconds wall clock.

## CI/CD

GitHub Actions workflow ([`.github/workflows/agentforge.yml`](.github/workflows/agentforge.yml))
runs AgentForge on every push and PR. Findings are posted as PR
comments with severity-prioritized actionable patches.

## Configuration

`config/agents.yaml` — per-agent model, token limits, temperature,
focus areas, plus consensus-engine and watcher tuning.

```yaml
agents:
  security:
    enabled: true
    model: mimo-v2.5-pro
    max_tokens: 8192
    temperature: 0.2
    severity_threshold: medium

consensus:
  enabled: true
  max_rounds: 4
  debate_pairs:
    - [security, performance]
    - [code_review, refactor]
    - [architecture, api_design]
    - [database, performance]
    - [i18n, code_review]

watcher:
  enabled: false
  poll_interval_seconds: 30
```

## Project structure

```
mimo-agentforge/
├── src/
│   ├── orchestrator.py         # Main coordinator (12 agents, parallel)
│   ├── consensus.py            # 4-round debate engine
│   ├── watcher.py              # Continuous monitoring daemon
│   ├── core/
│   │   ├── llm_client.py       # MiMo API client (rate limit, retry)
│   │   ├── analyzer.py         # Codebase ingestion + AST
│   │   ├── knowledge_base.py   # TF-IDF RAG layer
│   │   └── reporter.py         # JSON / Markdown / PDF export
│   ├── agents/
│   │   ├── base.py             # BaseAgent + LLMClient + Finding
│   │   ├── code_review.py
│   │   ├── security.py
│   │   ├── test_gen.py
│   │   ├── performance.py
│   │   ├── architecture.py
│   │   ├── doc_gen.py
│   │   ├── refactor.py
│   │   ├── migration.py
│   │   ├── api_design.py
│   │   ├── database.py
│   │   ├── i18n.py
│   │   └── dependencies.py
│   └── dashboard/
│       ├── app.py              # FastAPI + WebSocket
│       └── templates/dashboard.html
├── scripts/
│   ├── run_analysis.py         # CLI entry point
│   └── bench_tokens.py         # Token-consumption benchmark
├── benchmarks/
│   ├── sample_self_analysis.json
│   └── sample_self_analysis.md
├── config/
│   ├── agents.yaml             # Per-agent + consensus + watcher config
│   └── example.env
├── docs/
│   ├── architecture.md
│   ├── architecture.svg
│   ├── agents.md
│   ├── token-economics.md
│   └── hermes-integration.md
├── tests/
│   └── test_orchestrator.py
└── .github/workflows/agentforge.yml
```

## Why we built this

The MiMo V2.5 series gives us a frontier reasoning model with cost-
effective access. The Hermes Agent gives us a robust orchestration
runtime. AgentForge is what happens when you point the two at every
hard engineering analysis problem at once and let them argue until
they agree.

This is not a demo. It's the kind of always-on platform a 50-person
engineering org puts in front of every PR — and the kind of workload
that justifies a serious Token Plan.

## License

MIT — see [LICENSE](LICENSE).

## Acknowledgments

- **Xiaomi MiMo Team** for the V2.5 reasoning models and the API
  platform that made this practical.
- **Nous Research** for Hermes Agent.
- The open-source community for `httpx`, `rich`, `fastapi`, `click`,
  `pyyaml`, and `pydantic`.

---

<p align="center">
  <b>Built with MiMo V2.5 · orchestrated by Hermes Agent · 12 agents thinking together</b>
</p>
