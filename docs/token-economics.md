# Token Economics

How AgentForge is engineered for **sustained, high-volume token consumption**
that justifies and exercises a Token Plan tier from the Xiaomi MiMo
100T grant program.

## Why High Token Burn Is a Feature, Not a Bug

Most code-analysis tools optimize for *minimal* LLM usage. AgentForge
optimizes for *quality*, accepting a 30-50x token amplification because
the resulting reports are usable as-is in production engineering reviews.

This makes AgentForge a perfect match for an open token grant: high
sustained consumption in service of real engineering value.

## Per-Run Token Breakdown (medium repo, ~1.9M tokens)

```
┌─────────────────────────────────────────────────────────┐
│ Round 1: Initial Analysis (12 agents × 3 passes)        │
│ ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓ 1.05M │
├─────────────────────────────────────────────────────────┤
│ Round 2: Peer Critique (5 debate pairs × 2 directions)  │
│ ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓                              370K     │
├─────────────────────────────────────────────────────────┤
│ Round 3: Agent Revision                                 │
│ ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓                                340K    │
├─────────────────────────────────────────────────────────┤
│ Round 4: Arbiter Synthesis                              │
│ ▓▓▓▓▓▓▓                                          140K   │
└─────────────────────────────────────────────────────────┘
                                                  Total: 1.9M
```

## Daily / Monthly Projections

| Scenario | Per run | Runs/day | Daily | Monthly |
|---|---:|---:|---:|---:|
| Solo dev, small repo | 540K | 2 | 1.08M | ~32M |
| Team of 3, medium | 1.9M | 4 | 7.6M | ~228M |
| Team of 10, large | 4.2M | 4 | 16.8M | ~504M |
| Enterprise CI | 9.8M | 4 | 39.2M | ~1.18B |
| **+Continuous watcher (10 dev)** | — | sustained | ~14M/day | **~421M/month** |

The watcher dominates burn at scale: every commit triggers a focused
re-analysis, so 50 commits/day across 4 repos with 4 agents ≈ 800 agent
runs/day, even if each is just ~17K tokens.

## Pricing Sanity Check (MiMo Pro tier estimates)

A 1.6B-token plan covers roughly:

- 5-10 enterprise teams running full analyses 4x daily, OR
- 50-100 dev teams using watcher mode, OR
- ~165 days of continuous CI for a 50-person org with mixed repos.

This is **operationally meaningful**, not vanity volume.

## Knobs to Tune Consumption

Want lower burn? `config/agents.yaml`:

```yaml
agents:
  test_gen:    {enabled: false}     # disable expensive agents
  doc_gen:     {enabled: false}
  i18n:        {enabled: false}
consensus:     {enabled: false}     # skip 4-round debate (~45% saving)
knowledge_base: {retrieval_k: 4}    # smaller context per pass
```

Want higher burn? Run more agents in parallel, enable consensus,
turn on the watcher with shorter intervals, run on every PR comment
not just initial PR.

## Live Token Tracking

The dashboard (`src/dashboard/app.py`) streams token consumption per
agent via WebSocket so teams can budget in real time. Daily/weekly/
monthly aggregates are persisted to `reports/` and exposed via a
Prometheus-compatible `/metrics` endpoint.

```bash
# Run benchmark on your own repo:
python -m scripts.bench_tokens --repo /path/to/repo --runs 3 --output benchmarks/your-results.json
```
