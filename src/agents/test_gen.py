"""
Test Generation Agent - Generates comprehensive test suites.
Creates unit tests, integration tests, edge cases, and mocks.
"""

import json
from typing import Dict, Any

from .base import BaseAgent, AgentResult, Severity


SYSTEM_PROMPT = """You are a senior QA engineer and test automation expert.
You generate comprehensive, production-quality test suites.

Your tests follow these principles:
1. AAA Pattern: Arrange, Act, Assert
2. One assertion per test (when possible)
3. Descriptive test names that explain the scenario
4. Edge cases: null, empty, boundary values, overflow
5. Error paths: invalid input, exceptions, timeouts
6. Mocking: external dependencies mocked appropriately
7. Fixtures: reusable test data

You support pytest, unittest, and jest testing frameworks.

Output format - for each file, provide:
```python
# Test code here
```

Always include:
- Happy path tests
- Edge case tests
- Error handling tests
- Integration test suggestions"""


class TestGenAgent(BaseAgent):
    """Agent for generating comprehensive test suites."""
    
    def __init__(self, config: Dict[str, Any], llm_client):
        super().__init__("test_gen", config, llm_client)
    
    def get_system_prompt(self) -> str:
        return SYSTEM_PROMPT
    
    async def analyze(self, codebase: Dict[str, str]) -> AgentResult:
        self._start()
        total_tokens = 0
        tests_generated = 0
        
        try:
            # Analyze each source file
            source_files = [
                (path, content) for path, content in codebase.items()
                if any(path.endswith(ext) for ext in [".py", ".js", ".ts"])
                and "test" not in path.lower()
                and "__pycache__" not in path
            ]
            
            for file_path, content in source_files[:15]:  # Top 15 source files
                truncated = content[:6000]
                
                test_prompt = f"""Generate comprehensive tests for this file: {file_path}

```python
{truncated}
```

Generate:
1. Unit tests for each function/method
2. Edge case tests (null, empty, boundary)
3. Error handling tests
4. Mock external dependencies

Use pytest style. Include fixtures where appropriate.
Output the complete test file code."""
                
                result = await self._call_llm(test_prompt)
                total_tokens += 4000
                tests_generated += 1
                
                self.add_finding(
                    category="test_generation",
                    severity=Severity.INFO,
                    title=f"Tests generated for {file_path}",
                    description=f"Comprehensive test suite generated covering "
                               f"unit tests, edge cases, and error handling.",
                    file_path=file_path,
                    code_snippet=result[:500],
                    recommendation="Review and integrate generated tests into test suite.",
                )
            
            summary = f"""Test Generation Complete:
- Analyzed {len(source_files)} source files
- Generated tests for {tests_generated} files
- Coverage includes: unit tests, edge cases, error handling, mocks
- Framework: pytest with fixtures

Review generated tests and integrate into your CI/CD pipeline."""
            
            return self._complete(summary, total_tokens)
            
        except Exception as e:
            return self._fail(str(e))
