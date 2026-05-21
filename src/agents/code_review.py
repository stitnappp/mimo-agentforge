"""
Code Review Agent - Analyzes code quality, patterns, and maintainability.
Performs multi-pass analysis: scan → deep-dive → recommendations.
"""

import json
from typing import Dict, Any, List

from .base import BaseAgent, AgentResult, AgentStatus, Severity, Finding


SYSTEM_PROMPT = """You are an expert code reviewer and software architect with 20+ years of experience.
You perform deep, thorough code analysis focusing on:

1. CODE QUALITY: Naming conventions, code clarity, DRY principle, SOLID principles
2. ANTI-PATTERNS: God classes, spaghetti code, magic numbers, deep nesting
3. COMPLEXITY: Cyclomatic complexity, cognitive complexity, method length
4. MAINTAINABILITY: Readability, modularity, coupling, cohesion
5. BEST PRACTICES: Language-specific idioms, framework conventions

You provide SPECIFIC, ACTIONABLE feedback with code examples.
You rate severity as: info, low, medium, high, critical.
You always suggest concrete improvements with code snippets.

Output MUST be valid JSON array of findings:
[{
  "category": "code_quality|anti_pattern|complexity|maintainability|best_practice",
  "severity": "info|low|medium|high|critical",
  "title": "Brief title",
  "description": "Detailed explanation",
  "file_path": "path/to/file.py",
  "line_number": 42,
  "code_snippet": "the problematic code",
  "recommendation": "How to fix it with example code"
}]"""


class CodeReviewAgent(BaseAgent):
    """Agent for comprehensive code quality analysis."""
    
    def __init__(self, config: Dict[str, Any], llm_client):
        super().__init__("code_review", config, llm_client)
    
    def get_system_prompt(self) -> str:
        return SYSTEM_PROMPT
    
    async def analyze(self, codebase: Dict[str, str]) -> AgentResult:
        self._start()
        total_tokens = 0
        
        try:
            # Phase 1: Quick scan of all files
            file_list = "\n".join(f"- {path} ({len(content)} chars)" for path, content in codebase.items())
            scan_prompt = f"""Analyze this codebase structure and identify the most critical files to review:

Files:
{file_list}

List the top 20 most important files to review in detail, with reasoning.
Output as JSON: [{{"file": "path", "reason": "why important", "priority": 1-5}}]"""
            
            scan_result = await self._call_llm(scan_prompt)
            total_tokens += 2000  # estimate
            
            # Phase 2: Deep analysis of each important file
            # Process in batches of 5 files for efficiency
            important_files = list(codebase.keys())[:20]  # Top 20 files
            
            for i in range(0, len(important_files), 3):
                batch = important_files[i:i+3]
                batch_content = ""
                for f in batch:
                    content = codebase[f][:8000]  # Truncate very large files
                    batch_content += f"\n=== {f} ===\n{content}\n"
                
                analysis_prompt = f"""Perform a thorough code review of these files:

{batch_content}

Focus on:
1. Code quality issues and anti-patterns
2. Complexity problems (deep nesting, long methods)
3. Naming and readability issues
4. Potential bugs or edge cases
5. Best practice violations

For each finding, provide:
- Category (code_quality/anti_pattern/complexity/maintainability/best_practice)
- Severity (info/low/medium/high/critical)
- Title, description, file path, line number
- Code snippet showing the issue
- Recommendation with fix example

Output as JSON array of findings."""
                
                result = await self._call_llm(analysis_prompt)
                total_tokens += 5000  # estimate
                
                # Parse findings
                try:
                    # Extract JSON from response
                    json_start = result.find("[")
                    json_end = result.rfind("]") + 1
                    if json_start >= 0 and json_end > json_start:
                        findings_data = json.loads(result[json_start:json_end])
                        for f in findings_data:
                            self.add_finding(
                                category=f.get("category", "code_quality"),
                                severity=Severity(f.get("severity", "medium")),
                                title=f.get("title", "Code issue"),
                                description=f.get("description", ""),
                                file_path=f.get("file_path"),
                                line_number=f.get("line_number"),
                                code_snippet=f.get("code_snippet"),
                                recommendation=f.get("recommendation"),
                            )
                except (json.JSONDecodeError, ValueError):
                    pass  # Continue even if parsing fails
            
            # Phase 3: Generate summary
            summary_prompt = f"""Based on the {len(self.findings)} findings from the code review, provide:
1. Overall code quality score (1-10)
2. Top 3 strengths of the codebase
3. Top 3 critical issues to address
4. Recommended action plan (prioritized)

Be concise but specific."""
            
            summary = await self._call_llm(summary_prompt, max_tokens=2048)
            total_tokens += 1500
            
            return self._complete(summary, total_tokens)
            
        except Exception as e:
            return self._fail(str(e))
