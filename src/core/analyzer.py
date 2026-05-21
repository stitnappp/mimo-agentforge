"""
Codebase Analyzer - Ingests and parses code repositories.
Handles file discovery, AST parsing, and code structure extraction.
"""

import os
from pathlib import Path
from typing import Dict, List, Set


# File extensions to analyze
CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".rs",
    ".rb", ".php", ".c", ".cpp", ".h", ".hpp", ".cs", ".swift",
    ".kt", ".scala", ".clj", ".ex", ".exs", ".erl", ".hs",
}

CONFIG_EXTENSIONS = {
    ".yaml", ".yml", ".json", ".toml", ".ini", ".cfg", ".conf",
    ".env", ".properties",
}

DOC_EXTENSIONS = {
    ".md", ".rst", ".txt", ".adoc",
}

# Directories to skip
SKIP_DIRS = {
    "node_modules", "__pycache__", ".git", ".svn", ".hg",
    "venv", "env", ".env", ".venv", "dist", "build",
    ".next", ".nuxt", "target", "vendor", ".tox",
    ".mypy_cache", ".pytest_cache", "htmlcov",
    ".idea", ".vscode", "coverage",
}

# Max file size to analyze (100KB)
MAX_FILE_SIZE = 100 * 1024


class CodebaseAnalyzer:
    """Ingests and analyzes code repositories."""
    
    def ingest(self, repo_path: str) -> Dict[str, str]:
        """
        Ingest a codebase and return file contents.
        
        Args:
            repo_path: Path to the repository root
        
        Returns:
            Dict mapping relative file paths to their contents
        """
        repo = Path(repo_path).resolve()
        if not repo.exists():
            raise FileNotFoundError(f"Repository not found: {repo_path}")
        
        codebase = {}
        
        for root, dirs, files in os.walk(repo):
            # Skip hidden and ignored directories
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
            
            for file in files:
                file_path = Path(root) / file
                rel_path = file_path.relative_to(repo)
                
                # Check extension
                ext = file_path.suffix.lower()
                if ext not in CODE_EXTENSIONS and ext not in CONFIG_EXTENSIONS and ext not in DOC_EXTENSIONS:
                    continue
                
                # Check file size
                try:
                    if file_path.stat().st_size > MAX_FILE_SIZE:
                        continue
                    if file_path.stat().st_size == 0:
                        continue
                except OSError:
                    continue
                
                # Read file
                try:
                    content = file_path.read_text(encoding="utf-8", errors="ignore")
                    codebase[str(rel_path)] = content
                except (OSError, UnicodeDecodeError):
                    continue
        
        return codebase
    
    def get_stats(self, codebase: Dict[str, str]) -> Dict[str, any]:
        """Get statistics about the codebase."""
        total_lines = 0
        total_chars = 0
        ext_counts = {}
        
        for path, content in codebase.items():
            lines = content.count("\n") + 1
            total_lines += lines
            total_chars += len(content)
            
            ext = Path(path).suffix.lower()
            ext_counts[ext] = ext_counts.get(ext, 0) + 1
        
        return {
            "total_files": len(codebase),
            "total_lines": total_lines,
            "total_chars": total_chars,
            "extension_distribution": ext_counts,
        }
