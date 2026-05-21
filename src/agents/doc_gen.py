"""
Documentation Generation Agent - Generates comprehensive documentation.
Creates README, API docs, architecture docs, and inline comments.
"""

import json
from typing import Dict, Any

from .base import BaseAgent, AgentResult, Severity


SYSTEM_PROMPT = """You are a technical writer and documentation expert.
You generate clear, comprehensive documentation including:

1. README files with setup instructions, usage examples, and architecture overview
2. API documentation with endpoint descriptions, parameters, and examples
3. Architecture decision records (ADRs)
4. Contributing guidelines
5. Inline code comments for complex logic

Your documentation is:
- Clear and concise
- Well-structured with proper headings
- Includes code examples
- Covers edge cases and troubleshooting
- Follows documentation best practices (Google style, Diataxis framework)"""


class DocGenAgent(BaseAgent):
    """Agent for documentation generation."""
    
    def __init__(self, config: Dict[str, Any], llm_client):
        super().__init__("doc_gen", config, llm_client)
    
    def get_system_prompt(self) -> str:
        return SYSTEM_PROMPT
    
    async def analyze(self, codebase: Dict[str, str]) -> AgentResult:
        self._start()
        total_tokens = 0
        
        try:
            # Analyze project for documentation gaps
            source_files = [
                (path, content) for path, content in codebase.items()
                if any(path.endswith(ext) for ext in [".py", ".js", ".ts"])
            ]
            
            # Check for existing documentation
            has_readme = any("readme" in p.lower() for p in codebase.keys())
            has_api_docs = any("api" in p.lower() and "doc" in p.lower() for p in codebase.keys())
            
            docs_needed = []
            if not has_readme:
                docs_needed.append("README.md")
            if not has_api_docs:
                docs_needed.append("API documentation")
            
            # Generate documentation suggestions
            for file_path, content in source_files[:10]:
                truncated = content[:4000]
                
                doc_prompt = f"""Analyze this file and identify documentation needs: {file_path}

```
{truncated}
```

Provide:
1. Missing docstrings for public functions/classes
2. Complex logic that needs comments
3. API endpoints that need documentation
4. Configuration options that need explanation

For each finding, provide the documentation text that should be added.
Output as JSON array with category, severity, title, description, file_path, recommendation."""
                
                result = await self._call_llm(doc_prompt)
                total_tokens += 3000
                
                try:
                    json_start = result.find("[")
                    json_end = result.rfind("]") + 1
                    if json_start >= 0 and json_end > json_start:
                        findings = json.loads(result[json_start:json_end])
                        for f in findings:
                            self.add_finding(
                                category=f.get("category", "documentation"),
                                severity=Severity(f.get("severity", "info")),
                                title=f.get("title", "Documentation gap"),
                                description=f.get("description", ""),
                                file_path=f.get("file_path", file_path),
                                recommendation=f.get("recommendation"),
                            )
                except (json.JSONDecodeError, ValueError):
                    pass
            
            summary = f"Documentation analysis complete: {len(self.findings)} gaps identified."
            return self._complete(summary, total_tokens)
            
        except Exception as e:
            return self._fail(str(e))
