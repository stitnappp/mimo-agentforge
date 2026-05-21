# Hermes Agent Integration

[Hermes Agent](https://hermes-agent.nousresearch.com) is the
orchestration runtime AgentForge uses to schedule and route work
to the MiMo API. Hermes handles auth, rate-limit management, retry,
and the cross-channel side effects (PR comments, Slack/Discord
broadcasts, etc.) so AgentForge can focus on the analysis itself.

## How AgentForge uses Hermes

AgentForge can run in two modes:

1. **Direct mode** — `MiMoClient` talks straight to
   `https://api.xiaomimimo.com/v1`. Used when running locally,
   in CI, or as a standalone CLI.

2. **Hermes mode** — `MiMoClient` is configured to route through a
   local Hermes daemon, which adds:
   - Sidecar token-tracking persisted across runs
   - Skill loading: AgentForge ships a `code-intelligence` skill that
     Hermes can attach to any agent task
   - Cross-platform delivery: results posted to Telegram, Discord,
     Slack, or any Hermes-connected channel
   - Cron scheduling: nightly full analyses, hourly diff scans

Switching modes is a single environment variable:

```bash
export AGENTFORGE_BACKEND=hermes      # or "direct"
export HERMES_PROFILE=mimo
```

## Hermes config snippet

```yaml
# ~/.hermes/config.yaml
providers:
  mimo:
    type: openai-compatible
    base_url: https://api.xiaomimimo.com/v1
    api_key: ${MIMO_API_KEY}
    models:
      - mimo-v2.5-pro
      - mimo-v2.5-pro-thinking

profiles:
  mimo:
    main_provider: mimo
    main_model: mimo-v2.5-pro

skills:
  code-intelligence:
    path: ~/.hermes/skills/agentforge
```

## Running AgentForge as a Hermes skill

After registering, you can drive AgentForge from anywhere Hermes is
connected:

```bash
hermes run "code-intelligence: analyze /home/user/projects/api-server with consensus enabled and post top 5 critical findings to #security"
```

Hermes:
1. Loads the code-intelligence skill (which knows about AgentForge's
   CLI surface).
2. Spawns a worker, sets `MIMO_API_KEY` from the profile.
3. Runs `python -m src.orchestrator --repo ... --agents all`.
4. Parses the report JSON.
5. Filters findings to severity ≥ critical.
6. Posts a formatted summary to the requested channel.

## Cron-driven continuous analysis

```bash
hermes cron create \
  --schedule "0 2 * * *" \
  --skill code-intelligence \
  --prompt "Run full AgentForge analysis on /var/repos/main and email the consensus report to platform-team@example.com"
```

This is the workload pattern that drives sustained token consumption
in production: a nightly full sweep + a per-PR incremental scan +
the watcher daemon for any commit-triggered focused analysis.

## Why this matters for the MiMo grant

Hermes Agent is one of the listed qualifying tools in the Xiaomi MiMo
100T grant program. AgentForge being Hermes-native means:

- Every AgentForge run that goes through Hermes is naturally tracked
  against your MiMo platform account.
- The skill is reusable across your entire team — set it up once on
  Hermes, and any team member can invoke "analyze repo X" from any
  channel.
- Token consumption is consolidated into a single MiMo account,
  making evaluation and billing trivial.
