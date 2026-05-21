"""
Report Generator - Creates comprehensive analysis reports.
Supports JSON, Markdown, and HTML output formats.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, Any


class ReportGenerator:
    """Generates and saves analysis reports."""
    
    def __init__(self, output_dir: str = "./reports"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def save(self, report, format: str = "json") -> str:
        """Save report to file."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"agentforge_{report.repo_name}_{timestamp}.{format}"
        filepath = self.output_dir / filename
        
        if format == "json":
            self._save_json(report, filepath)
        elif format == "markdown":
            self._save_markdown(report, filepath)
        
        return str(filepath)
    
    def _save_json(self, report, filepath: Path):
        """Save as JSON."""
        with open(filepath, "w") as f:
            json.dump(report.to_dict(), f, indent=2, default=str)
        
        # Also save a latest symlink
        latest = self.output_dir / f"agentforge_{report.repo_name}_latest.json"
        if latest.exists() or latest.is_symlink():
            latest.unlink()
        latest.symlink_to(filepath.name)
    
    def _save_markdown(self, report, filepath: Path):
        """Save as Markdown."""
        with open(filepath.with_suffix(".md"), "w") as f:
            f.write(f"# AgentForge Analysis Report\n\n")
            f.write(f"**Repository:** {report.repo_name}\n")
            f.write(f"**Date:** {report.timestamp}\n")
            f.write(f"**Duration:** {report.duration_seconds:.1f}s\n")
            f.write(f"**Total Tokens:** {report.total_tokens:,}\n\n")
            
            f.write(f"## Summary\n\n")
            summary = report.summary
            f.write(f"- **Health Score:** {summary.get('health_score', 0)}/100\n")
            f.write(f"- **Total Findings:** {summary.get('total_findings', 0)}\n\n")
            
            f.write(f"## Agent Results\n\n")
            for name, result in report.agent_results.items():
                f.write(f"### {name}\n")
                f.write(f"- Status: {result.get('status', 'unknown')}\n")
                f.write(f"- Findings: {result.get('findings_count', 0)}\n")
                f.write(f"- Tokens: {result.get('tokens_used', 0):,}\n")
                f.write(f"- Duration: {result.get('duration', 0):.1f}s\n\n")
