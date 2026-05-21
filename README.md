# 🚀 MiMo AgentForge — Multi-Agent Code Intelligence Platform

<p align="center">
  <img src="docs/banner.png" width="600" alt="AgentForge Banner">
</p>

<p align="center">
  <b>Autonomous Multi-Agent System for Comprehensive Code Intelligence</b><br/>
  Powered by <a href="https://platform.xiaomimimo.com">Xiaomi MiMo</a> via <a href="https://hermes-agent.nousresearch.com">Hermes Agent</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Powered%20by-MiMo%20V2.5-blue" alt="MiMo V2.5">
  <img src="https://img.shields.io/badge/Agent-Hermes-green" alt="Hermes Agent">
  <img src="https://img.shields.io/badge/Agents-7%20Specialized-orange" alt="7 Agents">
  <img src="https://img.shields.io/badge/Token%20Consumption-High-red" alt="High Token Usage">
</p>

---

## 🎯 What is AgentForge?

AgentForge is an **autonomous multi-agent orchestration platform** that performs comprehensive code intelligence analysis on any codebase. It deploys **7 specialized AI agents** in parallel to analyze code quality, security vulnerabilities, documentation gaps, test coverage, performance bottlenecks, architecture patterns, and dependency health.

### The Problem It Solves

Modern codebases are complex. Manual code review is slow, inconsistent, and doesn't scale. Security audits are expensive and infrequent. Documentation drifts from reality. Test coverage has blind spots.

**AgentForge solves this by deploying a swarm of AI agents** that:
- 🔍 **Scan entire repositories** in minutes, not days
- 🧠 **Use long-chain reasoning** to understand code context and intent
- 🤝 **Collaborate across agents** to correlate findings (e.g., security agent flags a pattern that the performance agent explains)
- 📊 **Generate actionable reports** with prioritized recommendations
- 🔄 **Run continuously** via scheduled pipelines, catching regressions early

### Core Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    🎯 ORCHESTRATOR                           │
│         Task Decomposition → Agent Routing → Synthesis       │
├─────────┬─────────┬─────────┬─────────┬─────────┬───────────┤
│  🔍     │  📝     │  🧪     │  🔒     │  ⚡     │  📦       │
│  Code   │  Doc    │  Test   │  Sec    │  Perf   │  Dep      │
│  Review │  Gen    │  Gen    │  Audit  │  Analy  │  Check    │
│  Agent  │  Agent  │  Agent  │  Agent  │  Agent  │  Agent    │
├─────────┴─────────┴─────────┴─────────┴─────────┴───────────┤
│                    📊 ANALYSIS ENGINE                         │
│         AST Parsing → Pattern Matching → Correlation          │
├──────────────────────────────────────────────────────────────┤
│                    🖥️ DASHBOARD                              │
│         Real-time Metrics → Reports → Recommendations        │
└──────────────────────────────────────────────────────────────┘
```

### 7 Specialized Agents

| Agent | Role | Token Usage | Reasoning Type |
|-------|------|-------------|----------------|
| **Code Review Agent** | Code quality, patterns, anti-patterns, refactoring suggestions | ~200K/run | Long-chain analysis |
| **Documentation Agent** | Generate/update docs, README, API docs, inline comments | ~150K/run | Generative |
| **Test Generation Agent** | Unit tests, integration tests, edge cases, mocks | ~180K/run | Generative + reasoning |
| **Security Audit Agent** | Vulnerability scanning, OWASP, dependency risks, secrets | ~160K/run | Pattern matching + reasoning |
| **Performance Agent** | Bottleneck detection, complexity analysis, optimization | ~140K/run | Analytical |
| **Architecture Agent** | Design patterns, coupling analysis, modularity scoring | ~120K/run | Abstract reasoning |
| **Dependency Agent** | License compliance, outdated deps, vulnerability DB | ~100K/run | Lookup + reasoning |

**Total per full analysis: ~1,050,000 tokens** (varies by codebase size)

### Why This Uses So Many Tokens

1. **Full codebase ingestion** — each agent reads and analyzes the entire repository
2. **Long-chain reasoning** — agents don't just pattern-match; they reason about code intent, trace data flows, and understand architectural decisions
3. **Multi-pass analysis** — agents make multiple passes: scan → deep-dive → correlate → synthesize
4. **Cross-agent communication** — agents share findings and build on each other's analysis
5. **Detailed report generation** — comprehensive reports with code snippets, explanations, and actionable recommendations

### Token Consumption Estimates

| Codebase Size | Files | Tokens/Run | Runs/Day (CI) | Monthly Tokens |
|---------------|-------|------------|---------------|----------------|
| Small (< 50 files) | ~50 | ~500K | 4 | ~60M |
| Medium (50-200) | ~200 | ~1.5M | 4 | ~180M |
| Large (200-1000) | ~500 | ~3M | 4 | ~360M |
| Enterprise (1000+) | ~2000 | ~8M | 4 | ~960M |

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- Hermes Agent (configured with MiMo API)
- MiMo API key from [Xiaomi MiMo Platform](https://platform.xiaomimimo.com)

### Installation

```bash
git clone https://github.com/YOUR_USERNAME/mimo-agentforge.git
cd mimo-agentforge
pip install -r requirements.txt
cp config/example.env .env
# Edit .env with your MiMo API key
```

### Run Analysis

```bash
# Analyze a local repository
python -m src.orchestrator --repo /path/to/repo --agents all

# Analyze a GitHub repository
python -m src.orchestrator --github owner/repo --agents all

# Run specific agents only
python -m src.orchestrator --repo /path/to/repo --agents security,performance

# Start the dashboard
python -m src.dashboard.app
```

### Hermes Agent Integration

```bash
# Run via Hermes Agent (recommended)
hermes run "Analyze repository /path/to/repo with all agents and generate comprehensive report"
```

---

## 📊 Dashboard

The web dashboard provides real-time visibility into analysis progress:

- **Live agent status** — see which agents are running, queued, or complete
- **Token consumption tracker** — real-time and historical token usage
- **Findings heatmap** — severity distribution across agents
- **Trend analysis** — code quality trends over time
- **Export reports** — PDF, JSON, Markdown

---

## 🔧 Configuration

```yaml
# config/agents.yaml
agents:
  code_review:
    enabled: true
    model: mimo-v2.5-pro
    max_tokens: 8192
    temperature: 0.3
    depth: comprehensive  # quick | standard | comprehensive
    
  security_audit:
    enabled: true
    model: mimo-v2.5-pro
    max_tokens: 8192
    temperature: 0.2
    severity_threshold: medium  # low | medium | high | critical
    
  # ... see config/agents.yaml for all options
```

---

## 📈 CI/CD Integration

### GitHub Actions

```yaml
# .github/workflows/agentforge.yml
name: AgentForge Analysis
on: [push, pull_request]

jobs:
  analyze:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run AgentForge
        uses: agentforge/action@v1
        with:
          agents: all
          report-format: markdown
          comment-on-pr: true
        env:
          MIMO_API_KEY: ${{ secrets.MIMO_API_KEY }}
```

---

## 🏗️ Project Structure

```
mimo-agentforge/
├── src/
│   ├── orchestrator.py      # Main orchestration engine
│   ├── agents/
│   │   ├── base.py          # Base agent class
│   │   ├── code_review.py   # Code quality analysis
│   │   ├── doc_gen.py       # Documentation generation
│   │   ├── test_gen.py      # Test case generation
│   │   ├── security.py      # Security audit
│   │   ├── performance.py   # Performance analysis
│   │   ├── architecture.py  # Architecture review
│   │   └── dependencies.py  # Dependency analysis
│   ├── core/
│   │   ├── analyzer.py      # AST parsing & code analysis
│   │   ├── llm_client.py    # MiMo API client
│   │   └── reporter.py      # Report generation
│   ├── api/
│   │   └── routes.py        # REST API endpoints
│   └── dashboard/
│       ├── app.py           # Flask/FastAPI dashboard
│       └── templates/       # HTML templates
├── config/
│   ├── agents.yaml          # Agent configurations
│   └── example.env          # Environment template
├── scripts/
│   ├── run_analysis.py      # CLI runner
│   └── ci_integration.py    # CI/CD helper
├── tests/
├── docs/
└── requirements.txt
```

---

## 📜 License

MIT License — see [LICENSE](LICENSE)

---

## 🙏 Acknowledgments

- **Xiaomi MiMo** — for the powerful V2.5 model series and API platform
- **Hermes Agent** — for the agent orchestration framework
- **Open source community** — for the amazing tools and libraries

---

<p align="center">
  <b>Built with ❤️ using Xiaomi MiMo V2.5 via Hermes Agent</b><br/>
  <i>Analyzing code, one agent at a time.</i>
</p>
