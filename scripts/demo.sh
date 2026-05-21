#!/usr/bin/env bash
# AgentForge demo — runs the full pipeline against this repo's own
# source code, then prints token totals and report locations.
#
# Usage: scripts/demo.sh [path-to-repo]
# Default target: this repository.
set -euo pipefail

REPO="${1:-$(pwd)}"
echo "▶ AgentForge demo — analyzing: $REPO"
echo "▶ Note: requires MIMO_API_KEY; reads from .env if present."

if [[ -f .env ]]; then
  set -o allexport; source .env; set +o allexport
fi

if [[ -z "${MIMO_API_KEY:-}" ]]; then
  echo "✗ MIMO_API_KEY not set. Get one at https://platform.xiaomimimo.com"
  exit 2
fi

python -m src.orchestrator --repo "$REPO" --agents code_review,security,refactor

echo
echo "✔ Demo complete. See reports/ for the generated JSON + Markdown."
echo "  Try: scripts/demo.sh /path/to/your/own/repo"
echo "  Try: docker compose up dashboard   # live UI on :8765"
echo "  Try: python -m src.mcp_server      # expose as MCP server"
