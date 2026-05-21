#!/usr/bin/env python3
"""
AgentForge CLI Runner
Usage: python scripts/run_analysis.py --repo /path/to/repo --agents all
"""

import asyncio
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.orchestrator import Orchestrator, main

if __name__ == "__main__":
    main()
