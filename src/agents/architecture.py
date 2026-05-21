"""
Architecture Analysis Agent - Evaluates software design and structure.
Analyzes design patterns, coupling, modularity, and scalability.
"""

import json
from typing import Dict, Any

from .base import BaseAgent, AgentResult, Severity


SYSTEM_PROMPT = """You are a principal software architect with expertise in:
- Design patterns (GoF, enterprise, cloud-native)
- Microservices architecture
- Domain-Driven Design (DDD)
- Clean Architecture / Hexagonal Architecture
- SOLID principles
- Coupling and cohesion analysis
- API design (REST, GraphQL, gRPC)
- Event-driven architecture
- Scalability patterns

You evaluate codebases holistically, looking at:
1. Overall architecture and layer separation
2. Module boundaries and dependencies
3. API design quality
4. Scalability bottlenecks
5. Technical debt indicators

Output MUST be valid JSON array:
[{
  "category": "pattern|coupling|modularity|api|scalability|debt",
  "severity": "info|low|medium|high|critical",
  "title": "Architecture finding",
  "description": "Detailed analysis",
  "file_path": "path",
  "recommendation": "How to improve"
}]"""


class ArchitectureAgent(BaseAgent):
    """Agent for architecture and design analysis."""
    
    def __init__(self, config: Dict[str, Any], llm_client):
        super().__init__("architecture", config, llm_client)
    
    def get_system_prompt(self) -> str:
        return SYSTEM_PROMPT
    
    async def analyze(self, codebase: Dict[str, str]) -> AgentResult:
        self._start()
        total_tokens = 0
        
        try:
            # Phase 1: Understand project structure
            structure = "\n".join(f"- {p}" for p in sorted(codebase.keys()))
            
            struct_prompt = f"""Analyze this project structure:

{structure}

Identify:
1. Architecture style (monolith, microservices, modular monolith, etc.)
2. Layer separation (presentation, business, data)
3. Module boundaries
4. Entry points and main flows
5. External dependencies

Output as JSON: {{"style": "...", "layers": [...], "modules": [...], "entry_points": [...], "concerns": [...]}}"""
            
            struct_result = await self._call_llm(struct_prompt)
            total_tokens += 3000
            
            # Phase 2: Deep architecture analysis
            # Sample key files from different layers
            key_files = list(codebase.items())[:15]
            code_sample = "\n\n".join(f"=== {p} ===\n{c[:3000]}" for p, c in key_files)
            
            arch_prompt = f"""Perform a deep architecture analysis:

{code_sample}

Evaluate:
1. Design pattern usage (appropriate or misused)
2. Coupling between modules (tight vs loose)
3. Separation of concerns
4. API design quality
5. Scalability concerns
6. Technical debt indicators
7. Dependency direction (should point inward)

For each finding, provide JSON with category, severity, title, description, file_path, recommendation.
Output as JSON array."""
            
            result = await self._call_llm(arch_prompt)
            total_tokens += 5000
            
            try:
                json_start = result.find("[")
                json_end = result.rfind("]") + 1
                if json_start >= 0 and json_end > json_start:
                    findings = json.loads(result[json_start:json_end])
                    for f in findings:
                        self.add_finding(
                            category=f.get("category", "pattern"),
                            severity=Severity(f.get("severity", "medium")),
                            title=f.get("title", "Architecture finding"),
                            description=f.get("description", ""),
                            file_path=f.get("file_path"),
                            recommendation=f.get("recommendation"),
                        )
            except (json.JSONDecodeError, ValueError):
                pass
            
            summary = f"Architecture analysis complete: {len(self.findings)} findings."
            return self._complete(summary, total_tokens)
            
        except Exception as e:
            return self._fail(str(e))
