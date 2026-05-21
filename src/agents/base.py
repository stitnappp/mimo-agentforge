"""
Base Agent Class for AgentForge
All specialized agents inherit from this base class.
Provides common functionality: LLM communication, token tracking, result formatting.
"""

import asyncio
import time
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List
from enum import Enum

import httpx
from pydantic import BaseModel


class AgentStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Severity(str, Enum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class Finding:
    """A single finding from an agent analysis."""
    agent: str
    category: str
    severity: Severity
    title: str
    description: str
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    code_snippet: Optional[str] = None
    recommendation: Optional[str] = None
    confidence: float = 0.8


@dataclass
class AgentResult:
    """Result container from an agent run."""
    agent_name: str
    status: AgentStatus
    findings: List[Finding] = field(default_factory=list)
    summary: str = ""
    tokens_used: int = 0
    duration_seconds: float = 0.0
    raw_output: Optional[str] = None
    error: Optional[str] = None


class LLMClient:
    """Client for MiMo API via Hermes Agent or direct API."""
    
    def __init__(self, api_key: str, base_url: str, model: str):
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.total_tokens_used = 0
        self._client = httpx.AsyncClient(timeout=300.0)
    
    async def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 8192,
        temperature: float = 0.3,
    ) -> Dict[str, Any]:
        """Send a completion request to MiMo API."""
        response = await self._client.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "max_tokens": max_tokens,
                "temperature": temperature,
            },
        )
        response.raise_for_status()
        data = response.json()
        
        usage = data.get("usage", {})
        tokens = usage.get("total_tokens", 0)
        self.total_tokens_used += tokens
        
        return {
            "content": data["choices"][0]["message"]["content"],
            "tokens_used": tokens,
            "finish_reason": data["choices"][0].get("finish_reason"),
        }
    
    async def close(self):
        await self._client.aclose()


class BaseAgent(ABC):
    """Base class for all analysis agents."""
    
    def __init__(self, name: str, config: Dict[str, Any], llm_client: LLMClient):
        self.name = name
        self.config = config
        self.llm = llm_client
        self.status = AgentStatus.IDLE
        self.findings: List[Finding] = []
        self._start_time: Optional[float] = None
    
    @abstractmethod
    def get_system_prompt(self) -> str:
        """Return the system prompt for this agent."""
        pass
    
    @abstractmethod
    async def analyze(self, codebase: Dict[str, str]) -> AgentResult:
        """Run the analysis on the given codebase."""
        pass
    
    async def _call_llm(self, prompt: str, max_tokens: int = None) -> str:
        """Helper to call LLM with agent's config."""
        result = await self.llm.complete(
            system_prompt=self.get_system_prompt(),
            user_prompt=prompt,
            max_tokens=max_tokens or self.config.get("max_tokens", 8192),
            temperature=self.config.get("temperature", 0.3),
        )
        return result["content"]
    
    def _start(self):
        self.status = AgentStatus.RUNNING
        self._start_time = time.time()
        self.findings = []
    
    def _complete(self, summary: str, tokens_used: int) -> AgentResult:
        self.status = AgentStatus.COMPLETED
        duration = time.time() - self._start_time if self._start_time else 0
        return AgentResult(
            agent_name=self.name,
            status=AgentStatus.COMPLETED,
            findings=self.findings,
            summary=summary,
            tokens_used=tokens_used,
            duration_seconds=duration,
        )
    
    def _fail(self, error: str) -> AgentResult:
        self.status = AgentStatus.FAILED
        duration = time.time() - self._start_time if self._start_time else 0
        return AgentResult(
            agent_name=self.name,
            status=AgentStatus.FAILED,
            error=error,
            duration_seconds=duration,
        )
    
    def add_finding(
        self,
        category: str,
        severity: Severity,
        title: str,
        description: str,
        **kwargs,
    ):
        self.findings.append(
            Finding(
                agent=self.name,
                category=category,
                severity=severity,
                title=title,
                description=description,
                **kwargs,
            )
        )
