"""Tests for the Consensus debate engine."""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock

from src.consensus import ConsensusEngine, DebateRound, ConsensusReport
from src.agents.base import AgentResult, AgentStatus, Finding, Severity


def _fake_result(name="security", findings_count=2):
    findings = [
        Finding(
            agent=name,
            category="injection",
            severity=Severity.HIGH,
            title=f"Issue {i}",
            description="something bad",
        )
        for i in range(findings_count)
    ]
    return AgentResult(
        agent_name=name,
        status=AgentStatus.COMPLETED,
        findings=findings,
        summary="ok",
        tokens_used=50000,
        duration_seconds=10.0,
    )


@pytest.mark.asyncio
async def test_consensus_runs_full_debate():
    llm = MagicMock()
    llm.complete = AsyncMock(return_value={
        "content": '{"summary": "agreed", "top_findings": []}',
        "tokens_used": 1234,
    })

    engine = ConsensusEngine(llm)
    results = {
        "security": _fake_result("security"),
        "performance": _fake_result("performance"),
        "code_review": _fake_result("code_review"),
        "refactor": _fake_result("refactor"),
    }
    report = await engine.run_debate(
        results,
        debate_pairs=[("security", "performance"), ("code_review", "refactor")],
    )
    assert isinstance(report, ConsensusReport)
    # 4 critiques (2 pairs x 2 directions) + 4 revisions + 1 arbiter = 9
    assert len(report.rounds) >= 8
    assert report.total_tokens > 0
    assert report.arbiter_summary
    assert 0 < report.confidence_score <= 1.0


@pytest.mark.asyncio
async def test_consensus_skips_missing_pairs():
    llm = MagicMock()
    llm.complete = AsyncMock(return_value={"content": "ok", "tokens_used": 100})
    engine = ConsensusEngine(llm)
    report = await engine.run_debate(
        {"security": _fake_result("security")},
        debate_pairs=[("security", "performance")],  # performance missing
    )
    # Only arbiter should run
    assert any(r.role == "arbiter" for r in report.rounds)
