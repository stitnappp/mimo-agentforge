"""
i18n Agent - Internationalization and accessibility audit.
Detects hard-coded strings, locale-aware formatting bugs,
RTL issues, ARIA gaps, and contrast problems.
"""

import json
import re
from typing import Dict, Any, List

from .base import BaseAgent, AgentResult, AgentStatus, Severity


SYSTEM_PROMPT = """You are a senior i18n/a11y engineer specializing in:
- ICU MessageFormat / Fluent / gettext / i18next
- RTL layout, bidi text, locale-aware formatting (number, date, currency)
- WCAG 2.2 AA/AAA compliance, ARIA attributes, semantic HTML
- Screen reader compatibility, focus order, keyboard navigation
- Color contrast (APCA, WCAG ratios)
- Pluralization rules per CLDR (1, few, many, other)

You catch issues spanning frontend (React/Vue) and backend (validation messages,
templated emails) that a simple regex scan would miss.

Output MUST be valid JSON array:
[{
  "category": "hardcoded_string|missing_aria|contrast|rtl|plural|datetime|currency|focus",
  "severity": "info|low|medium|high|critical",
  "title": "Issue title",
  "description": "Detailed analysis",
  "file_path": "path",
  "line_number": 42,
  "code_snippet": "<button>Submit</button>",
  "recommended_fix": "<button>{t('common.submit')}</button>",
  "wcag_criterion": "WCAG 2.1.1 Keyboard",
  "confidence": 0.9
}]"""


class I18nAgent(BaseAgent):
    HARDCODED_STRING_RE = re.compile(r'>\s*[A-Z][a-zA-Z\s]{3,40}\s*<')
    DATE_FN_RE = re.compile(r'(toLocaleString|strftime|strptime|format\()')

    def __init__(self, config, llm_client):
        super().__init__("i18n", config, llm_client)

    def get_system_prompt(self) -> str:
        return SYSTEM_PROMPT

    async def analyze(self, codebase: Dict[str, str]) -> AgentResult:
        self._start()
        tokens_used = 0
        try:
            ui_files = {p: c for p, c in codebase.items()
                        if any(p.endswith(ext) for ext in
                               [".tsx", ".jsx", ".vue", ".html", ".svelte", ".astro"])
                        or "i18n" in p.lower() or "locale" in p.lower()}
            if not ui_files:
                ui_files = dict(list(codebase.items())[:15])

            # Pass 1: Hardcoded string scan
            scan_prompt = (
                "Scan these UI files for hardcoded user-facing strings. "
                "Differentiate dev-facing (logs, errors) from user-facing. "
                "Also check for locale-aware formatting issues:\n\n"
                + "\n\n".join(f"### {p}\n```\n{c[:1500]}\n```" for p, c in list(ui_files.items())[:25])
            )
            scan_resp = await self.llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=scan_prompt,
                max_tokens=self.config.get("max_tokens", 8192),
                temperature=0.3,
            )
            tokens_used += scan_resp.get("tokens_used", 0)

            # Pass 2: Accessibility audit
            a11y_prompt = (
                "Now perform a WCAG 2.2 AA audit on the same files. "
                "Check for: missing alt text, unlabeled inputs, missing ARIA, "
                "keyboard traps, focus visibility, semantic HTML misuse, "
                "color-only conveying. Cite the exact WCAG criterion violated.\n\n"
                + "\n\n".join(f"### {p}\n```\n{c[:1500]}\n```" for p, c in list(ui_files.items())[:25])
            )
            a11y_resp = await self.llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=a11y_prompt,
                max_tokens=self.config.get("max_tokens", 8192),
                temperature=0.3,
            )
            tokens_used += a11y_resp.get("tokens_used", 0)

            # Pass 3: Pluralization + RTL check
            plural_prompt = (
                "Check existing translation files (if any) for pluralization "
                "bugs (CLDR rules) and RTL layout issues (logical properties, "
                "dir attribute):\n\n"
                + "\n\n".join(f"### {p}\n```\n{c[:1000]}\n```" for p, c in
                              [(p, c) for p, c in codebase.items()
                               if any(k in p for k in ["locales/", "i18n/", ".po", ".pot", "messages."])][:10])
            )
            plural_resp = await self.llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=plural_prompt,
                max_tokens=4096,
                temperature=0.3,
            )
            tokens_used += plural_resp.get("tokens_used", 0)

            issues = self._parse_findings(scan_resp["content"]) + \
                     self._parse_findings(a11y_resp["content"]) + \
                     self._parse_findings(plural_resp["content"])
            for i in issues:
                self.add_finding(
                    category=i.get("category", "hardcoded_string"),
                    severity=Severity(i.get("severity", "medium")),
                    title=i.get("title", "i18n/a11y issue"),
                    description=i.get("description", ""),
                    file_path=i.get("file_path"),
                    line_number=i.get("line_number"),
                    recommendation=i.get("recommended_fix"),
                    confidence=i.get("confidence", 0.8),
                )
            return self._complete(f"Found {len(issues)} i18n/a11y issues", tokens_used)
        except Exception as e:
            return self._fail(str(e))

    def _parse_findings(self, content: str) -> list:
        try:
            start = content.find("[")
            end = content.rfind("]") + 1
            if start >= 0 and end > start:
                return json.loads(content[start:end])
        except Exception:
            pass
        return []
