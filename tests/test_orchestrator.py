"""
Tests for AgentForge Orchestrator
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch

from src.agents.base import BaseAgent, AgentResult, AgentStatus, Severity


class TestBaseAgent:
    """Test the base agent functionality."""
    
    def test_severity_enum(self):
        assert Severity.CRITICAL.value == "critical"
        assert Severity.HIGH.value == "high"
        assert Severity.MEDIUM.value == "medium"
    
    def test_agent_status(self):
        assert AgentStatus.IDLE.value == "idle"
        assert AgentStatus.RUNNING.value == "running"
        assert AgentStatus.COMPLETED.value == "completed"


class TestOrchestrator:
    """Test the orchestrator."""
    
    def test_import(self):
        """Test that orchestrator can be imported."""
        from src.orchestrator import Orchestrator
        assert Orchestrator is not None
    
    def test_analysis_report(self):
        """Test AnalysisReport creation."""
        from src.orchestrator import AnalysisReport
        from datetime import datetime
        
        report = AnalysisReport(
            repo_name="test-repo",
            repo_path="/tmp/test",
            timestamp=datetime.now().isoformat(),
            duration_seconds=10.5,
            total_tokens=50000,
        )
        
        assert report.repo_name == "test-repo"
        assert report.total_tokens == 50000
        
        d = report.to_dict()
        assert "repo_name" in d
        assert "total_tokens" in d


class TestAnalyzer:
    """Test the codebase analyzer."""
    
    def test_import(self):
        from src.core.analyzer import CodebaseAnalyzer
        assert CodebaseAnalyzer is not None
    
    def test_skip_dirs(self):
        from src.core.analyzer import SKIP_DIRS
        assert "node_modules" in SKIP_DIRS
        assert "__pycache__" in SKIP_DIRS
        assert ".git" in SKIP_DIRS


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
