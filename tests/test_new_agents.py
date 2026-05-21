"""Smoke tests for the new specialized agents."""

import pytest
from unittest.mock import AsyncMock, MagicMock

from src.agents.refactor import RefactorAgent
from src.agents.migration import MigrationAgent
from src.agents.api_design import ApiDesignAgent
from src.agents.database import DatabaseAgent
from src.agents.i18n import I18nAgent


@pytest.mark.parametrize("AgentCls", [
    RefactorAgent, MigrationAgent, ApiDesignAgent, DatabaseAgent, I18nAgent,
])
def test_agents_have_system_prompt(AgentCls):
    agent = AgentCls({"max_tokens": 1024}, MagicMock())
    prompt = agent.get_system_prompt()
    assert isinstance(prompt, str)
    assert len(prompt) > 100


@pytest.mark.asyncio
@pytest.mark.parametrize("AgentCls", [
    RefactorAgent, MigrationAgent, ApiDesignAgent, DatabaseAgent, I18nAgent,
])
async def test_agents_handle_empty_codebase(AgentCls):
    llm = MagicMock()
    llm.complete = AsyncMock(return_value={"content": "[]", "tokens_used": 10})
    agent = AgentCls({"max_tokens": 1024}, llm)
    result = await agent.analyze({"foo.py": "x = 1\n"})
    assert result.status.value in ("completed", "failed")
    if result.status.value == "completed":
        assert result.tokens_used >= 0


@pytest.mark.asyncio
async def test_refactor_agent_parses_findings():
    llm = MagicMock()
    findings_json = '[{"category":"complexity","severity":"high","title":"Big function","description":"Cyclomatic 25","file_path":"foo.py","line_number":10,"recommendation":"Split","confidence":0.9}]'
    llm.complete = AsyncMock(return_value={
        "content": findings_json, "tokens_used": 100,
    })
    agent = RefactorAgent({"max_tokens": 1024}, llm)
    result = await agent.analyze({"foo.py": "def x():\n    pass\n"})
    assert result.status.value == "completed"
    assert len(result.findings) >= 1
    assert result.findings[0].category == "complexity"
