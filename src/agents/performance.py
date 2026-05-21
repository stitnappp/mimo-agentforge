"""
Performance Analysis Agent - Identifies bottlenecks and optimization opportunities.
Analyzes time/space complexity, database queries, caching, and async patterns.
"""

import json
from typing import Dict, Any

from .base import BaseAgent, AgentResult, Severity


SYSTEM_PROMPT = """You are a performance engineering expert with deep knowledge of:
- Algorithm complexity analysis (Big O)
- Database query optimization
- Memory profiling and leak detection
- Caching strategies (Redis, CDN, application-level)
- Async/concurrent programming patterns
- I/O optimization
- Resource pooling
- Lazy loading and pagination

You identify performance bottlenecks with SPECIFIC metrics and solutions.
You provide before/after code examples showing the optimization.

Output MUST be valid JSON array:
[{
  "category": "complexity|database|caching|memory|async|io|pooling",
  "severity": "info|low|medium|high|critical",
  "title": "Performance issue",
  "description": "Detailed analysis with complexity numbers",
  "file_path": "path",
  "line_number": N,
  "code_snippet": "slow code",
  "recommendation": "optimized code example",
  "estimated_improvement": "10x faster / 50% less memory"
}]"""


class PerformanceAgent(BaseAgent):
    """Agent for performance analysis and optimization."""
    
    def __init__(self, config: Dict[str, Any], llm_client):
        super().__init__("performance", config, llm_client)
    
    def get_system_prompt(self) -> str:
        return SYSTEM_PROMPT
    
    async def analyze(self, codebase: Dict[str, str]) -> AgentResult:
        self._start()
        total_tokens = 0
        
        try:
            # Analyze each file for performance issues
            source_files = [
                (path, content) for path, content in codebase.items()
                if any(path.endswith(ext) for ext in [".py", ".js", ".ts", ".java", ".go"])
            ]
            
            for file_path, content in source_files[:20]:
                truncated = content[:6000]
                
                perf_prompt = f"""Analyze this file for performance issues: {file_path}

```
{truncated}
```

Check for:
1. Time complexity issues (O(n²) or worse)
2. Space complexity issues
3. N+1 query problems
4. Missing caching opportunities
5. Blocking I/O in async contexts
6. Memory leaks (unclosed resources, growing collections)
7. Inefficient data structures
8. Missing pagination
9. Redundant computations

For each issue, provide:
- Category, severity, title, description
- File path, line number, code snippet
- Optimized code recommendation
- Estimated performance improvement

Output as JSON array."""
                
                result = await self._call_llm(perf_prompt)
                total_tokens += 4000
                
                try:
                    json_start = result.find("[")
                    json_end = result.rfind("]") + 1
                    if json_start >= 0 and json_end > json_start:
                        findings = json.loads(result[json_start:json_end])
                        for f in findings:
                            self.add_finding(
                                category=f.get("category", "complexity"),
                                severity=Severity(f.get("severity", "medium")),
                                title=f.get("title", "Performance issue"),
                                description=f.get("description", ""),
                                file_path=f.get("file_path", file_path),
                                line_number=f.get("line_number"),
                                code_snippet=f.get("code_snippet"),
                                recommendation=f.get("recommendation"),
                            )
                except (json.JSONDecodeError, ValueError):
                    pass
            
            summary = f"Performance analysis complete: {len(self.findings)} issues identified."
            return self._complete(summary, total_tokens)
            
        except Exception as e:
            return self._fail(str(e))
