"""
Dependency Analysis Agent - Checks dependency health and compliance.
Analyzes licenses, vulnerabilities, outdated packages, and unused deps.
"""

import json
import re
from typing import Dict, Any

from .base import BaseAgent, AgentResult, Severity


SYSTEM_PROMPT = """You are a DevSecOps expert specializing in dependency management.
You analyze project dependencies for:

1. LICENSE COMPLIANCE: GPL contamination, incompatible licenses
2. VULNERABILITY RISK: Known CVEs, supply chain risks
3. OUTDATED PACKAGES: Major version behind, deprecated
4. UNUSED DEPENDENCIES: Dead code, unnecessary imports
5. VERSION CONFLICTS: Incompatible version requirements

Output MUST be valid JSON array:
[{
  "category": "license|vulnerability|outdated|unused|conflict",
  "severity": "info|low|medium|high|critical",
  "title": "Dependency issue",
  "description": "Detailed explanation",
  "file_path": "requirements.txt or package.json",
  "recommendation": "How to fix"
}]"""


class DependencyAgent(BaseAgent):
    """Agent for dependency health analysis."""
    
    def __init__(self, config: Dict[str, Any], llm_client):
        super().__init__("dependencies", config, llm_client)
    
    def get_system_prompt(self) -> str:
        return SYSTEM_PROMPT
    
    async def analyze(self, codebase: Dict[str, str]) -> AgentResult:
        self._start()
        total_tokens = 0
        
        try:
            # Find dependency files
            dep_files = {
                path: content for path, content in codebase.items()
                if any(name in path.lower() for name in [
                    "requirements", "package.json", "pyproject.toml",
                    "go.mod", "cargo.toml", "pom.xml", "build.gradle",
                    "gemfile", "composer.json"
                ])
            }
            
            if not dep_files:
                return self._complete("No dependency files found.", 0)
            
            for file_path, content in dep_files.items():
                dep_prompt = f"""Analyze these dependencies: {file_path}

```
{content}
```

Check for:
1. License risks (GPL, AGPL in commercial projects)
2. Known vulnerable packages
3. Severely outdated packages
4. Potentially unused dependencies
5. Version pinning issues (too loose or too strict)

For each issue, output JSON with category, severity, title, description, file_path, recommendation.
Output as JSON array."""
                
                result = await self._call_llm(dep_prompt)
                total_tokens += 3000
                
                try:
                    json_start = result.find("[")
                    json_end = result.rfind("]") + 1
                    if json_start >= 0 and json_end > json_start:
                        findings = json.loads(result[json_start:json_end])
                        for f in findings:
                            self.add_finding(
                                category=f.get("category", "vulnerability"),
                                severity=Severity(f.get("severity", "medium")),
                                title=f.get("title", "Dependency issue"),
                                description=f.get("description", ""),
                                file_path=f.get("file_path", file_path),
                                recommendation=f.get("recommendation"),
                            )
                except (json.JSONDecodeError, ValueError):
                    pass
            
            summary = f"Dependency analysis complete: {len(self.findings)} findings across {len(dep_files)} dependency files."
            return self._complete(summary, total_tokens)
            
        except Exception as e:
            return self._fail(str(e))
