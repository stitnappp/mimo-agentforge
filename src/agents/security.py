"""
Security Audit Agent - Comprehensive security vulnerability analysis.
Checks OWASP Top 10, dependency vulnerabilities, secrets, and more.
"""

import json
import re
from typing import Dict, Any, List

from .base import BaseAgent, AgentResult, AgentStatus, Severity


SYSTEM_PROMPT = """You are a senior security engineer and penetration tester with expertise in:
- OWASP Top 10 vulnerabilities
- Static Application Security Testing (SAST)
- Dependency vulnerability analysis
- Secrets detection (API keys, tokens, passwords)
- Authentication and authorization flaws
- Injection vulnerabilities (SQL, XSS, CSRF, command injection)
- Data exposure and privacy issues
- Cryptographic weaknesses

You perform THOROUGH security audits. You assume the worst and verify.
You provide CVSS-like severity scoring.

Output MUST be valid JSON array of findings:
[{
  "category": "injection|auth|secrets|data_exposure|dependency|crypto|config|owasp",
  "severity": "info|low|medium|high|critical",
  "title": "Vulnerability title",
  "description": "Detailed description with attack scenario",
  "file_path": "path/to/file",
  "line_number": 42,
  "code_snippet": "vulnerable code",
  "recommendation": "How to fix with secure code example",
  "cwe_id": "CWE-89",
  "confidence": 0.9
}]"""


class SecurityAgent(BaseAgent):
    """Agent for security vulnerability analysis."""
    
    # Common secret patterns
    SECRET_PATTERNS = [
        (r"""api[_-]?key\s*[=:]\s*['"][^'"]+['"]""", "API Key"),
        (r"""secret[_-]?key\s*[=:]\s*['"][^'"]+['"]""", "Secret Key"),
        (r"""password\s*[=:]\s*['"][^'"]+['"]""", "Hardcoded Password"),
        (r"""token\s*[=:]\s*['"][^'"]+['"]""", "Token"),
        (r"BEGIN\s+(RSA\s+)?PRIVATE\s+KEY", "Private Key"),
        (r"mongodb://[^\s]+", "MongoDB Connection String"),
        (r"postgres://[^\s]+", "PostgreSQL Connection String"),
    ]
    
    def __init__(self, config: Dict[str, Any], llm_client):
        super().__init__("security", config, llm_client)
    
    def get_system_prompt(self) -> str:
        return SYSTEM_PROMPT
    
    async def analyze(self, codebase: Dict[str, str]) -> AgentResult:
        self._start()
        total_tokens = 0
        
        try:
            # Phase 1: Static pattern matching for secrets
            for file_path, content in codebase.items():
                for pattern, name in self.SECRET_PATTERNS:
                    matches = re.finditer(pattern, content, re.IGNORECASE)
                    for match in matches:
                        line_num = content[:match.start()].count("\n") + 1
                        self.add_finding(
                            category="secrets",
                            severity=Severity.CRITICAL,
                            title=f"Potential {name} Detected",
                            description=f"A potential {name} was found in {file_path}. "
                                       f"Hardcoded secrets are a critical security risk.",
                            file_path=file_path,
                            line_number=line_num,
                            code_snippet=match.group()[:100],
                            recommendation="Move secrets to environment variables or a secrets manager.",
                        )
            
            # Phase 2: AI-powered deep security analysis
            for file_path, content in list(codebase.items())[:30]:  # Top 30 files
                if not any(file_path.endswith(ext) for ext in [".py", ".js", ".ts", ".java", ".go", ".rs", ".rb"]):
                    continue
                
                truncated = content[:6000]
                security_prompt = f"""Perform a security audit on this file: {file_path}

```
{truncated}
```

Check for:
1. SQL Injection / NoSQL Injection
2. XSS vulnerabilities
3. Command injection
4. Path traversal
5. Insecure deserialization
6. Missing authentication/authorization
7. CSRF vulnerabilities
8. Insecure cryptography
9. Information disclosure
10. Race conditions

For each vulnerability found, output JSON:
[{{
  "category": "injection|auth|secrets|data_exposure|crypto|config",
  "severity": "critical|high|medium|low|info",
  "title": "Vulnerability name",
  "description": "Detailed explanation with attack scenario",
  "file_path": "{file_path}",
  "line_number": N,
  "code_snippet": "vulnerable code",
  "recommendation": "Secure alternative with code example",
  "cwe_id": "CWE-XXX"
}}]

If no vulnerabilities found, return []"""
                
                result = await self._call_llm(security_prompt)
                total_tokens += 4000
                
                try:
                    json_start = result.find("[")
                    json_end = result.rfind("]") + 1
                    if json_start >= 0 and json_end > json_start:
                        findings = json.loads(result[json_start:json_end])
                        for f in findings:
                            self.add_finding(
                                category=f.get("category", "config"),
                                severity=Severity(f.get("severity", "medium")),
                                title=f.get("title", "Security issue"),
                                description=f.get("description", ""),
                                file_path=f.get("file_path", file_path),
                                line_number=f.get("line_number"),
                                code_snippet=f.get("code_snippet"),
                                recommendation=f.get("recommendation"),
                            )
                except (json.JSONDecodeError, ValueError):
                    pass
            
            # Phase 3: Summary
            critical = sum(1 for f in self.findings if f.severity == Severity.CRITICAL)
            high = sum(1 for f in self.findings if f.severity == Severity.HIGH)
            
            summary = f"""Security Audit Complete:
- {len(self.findings)} total findings
- {critical} CRITICAL vulnerabilities
- {high} HIGH severity issues
- {len(self.findings) - critical - high} medium/low/info findings

{"⚠️ IMMEDIATE ACTION REQUIRED: Critical vulnerabilities detected!" if critical > 0 else "No critical vulnerabilities found."}
{"🔴 High severity issues should be addressed before next release." if high > 0 else ""}"""
            
            return self._complete(summary, total_tokens)
            
        except Exception as e:
            return self._fail(str(e))
