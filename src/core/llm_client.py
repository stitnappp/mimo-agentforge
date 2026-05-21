"""
MiMo API Client with rate limiting, retry logic, and token tracking.
Supports both direct API calls and Hermes Agent delegation.
"""

import asyncio
import time
import json
import os
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field

import httpx
from rich.console import Console

console = Console()


@dataclass
class TokenUsage:
    """Track token consumption across all agents."""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    requests: int = 0
    cost_estimate: float = 0.0
    
    def add(self, prompt: int, completion: int):
        self.prompt_tokens += prompt
        self.completion_tokens += completion
        self.total_tokens += prompt + completion
        self.requests += 1


class RateLimiter:
    """Token bucket rate limiter for API calls."""
    
    def __init__(self, requests_per_minute: int = 60, tokens_per_minute: int = 1000000):
        self.rpm = requests_per_minute
        self.tpm = tokens_per_minute
        self._request_times: List[float] = []
        self._token_counts: List[tuple] = []  # (timestamp, count)
        self._lock = asyncio.Lock()
    
    async def acquire(self, estimated_tokens: int = 0):
        """Wait until we can make another request."""
        async with self._lock:
            now = time.time()
            # Clean old entries
            self._request_times = [t for t in self._request_times if now - t < 60]
            self._token_counts = [(t, c) for t, c in self._token_counts if now - t < 60]
            
            # Check RPM
            while len(self._request_times) >= self.rpm:
                wait = 60 - (now - self._request_times[0])
                if wait > 0:
                    console.print(f"[yellow]Rate limit: waiting {wait:.1f}s for RPM[/yellow]")
                    await asyncio.sleep(wait)
                now = time.time()
                self._request_times = [t for t in self._request_times if now - t < 60]
            
            # Check TPM
            current_tokens = sum(c for _, c in self._token_counts)
            while current_tokens + estimated_tokens > self.tpm:
                wait = 60 - (now - self._token_counts[0][0])
                if wait > 0:
                    console.print(f"[yellow]Rate limit: waiting {wait:.1f}s for TPM[/yellow]")
                    await asyncio.sleep(wait)
                now = time.time()
                self._token_counts = [(t, c) for t, c in self._token_counts if now - t < 60]
                current_tokens = sum(c for _, c in self._token_counts)
            
            self._request_times.append(now)


class MiMoClient:
    """Async client for Xiaomi MiMo API."""
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
    ):
        self.api_key = api_key or os.getenv("MIMO_API_KEY", "")
        self.base_url = base_url or os.getenv("MIMO_BASE_URL", "https://api.xiaomimimo.com/v1")
        self.model = model or os.getenv("MIMO_MODEL", "mimo-v2.5-pro")
        self.usage = TokenUsage()
        self.rate_limiter = RateLimiter()
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(300.0, connect=30.0),
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
        self._retry_delays = [1, 2, 4, 8, 16]
    
    async def complete(
        self,
        messages: List[Dict[str, str]],
        max_tokens: int = 8192,
        temperature: float = 0.3,
        response_format: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """Send a chat completion request with retry logic."""
        estimated_tokens = sum(len(m.get("content", "")) // 4 for m in messages) + max_tokens
        
        for attempt, delay in enumerate(self._retry_delays):
            try:
                await self.rate_limiter.acquire(estimated_tokens)
                
                payload = {
                    "model": self.model,
                    "messages": messages,
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                }
                if response_format:
                    payload["response_format"] = response_format
                
                response = await self._client.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
                
                if response.status_code == 429:
                    retry_after = int(response.headers.get("Retry-After", delay))
                    console.print(f"[yellow]Rate limited, retrying in {retry_after}s...[/yellow]")
                    await asyncio.sleep(retry_after)
                    continue
                
                response.raise_for_status()
                data = response.json()
                
                usage = data.get("usage", {})
                self.usage.add(
                    prompt=usage.get("prompt_tokens", 0),
                    completion=usage.get("completion_tokens", 0),
                )
                
                return {
                    "content": data["choices"][0]["message"]["content"],
                    "tokens_used": usage.get("total_tokens", 0),
                    "finish_reason": data["choices"][0].get("finish_reason"),
                }
                
            except httpx.HTTPStatusError as e:
                if e.response.status_code >= 500 and attempt < len(self._retry_delays) - 1:
                    console.print(f"[red]Server error {e.response.status_code}, retrying in {delay}s...[/red]")
                    await asyncio.sleep(delay)
                    continue
                raise
            except httpx.TimeoutException:
                if attempt < len(self._retry_delays) - 1:
                    console.print(f"[red]Timeout, retrying in {delay}s...[/red]")
                    await asyncio.sleep(delay)
                    continue
                raise
    
    async def close(self):
        await self._client.aclose()
    
    def get_usage_summary(self) -> Dict[str, Any]:
        return {
            "total_tokens": self.usage.total_tokens,
            "prompt_tokens": self.usage.prompt_tokens,
            "completion_tokens": self.usage.completion_tokens,
            "total_requests": self.usage.requests,
        }
