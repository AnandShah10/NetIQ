#!/usr/bin/env python3
"""
Convenience launcher for NetStat.
Run from the project root:  python run.py
"""

import sys
import os

# Ensure the project root is on the Python path so that
# `from backend import ...` works regardless of cwd.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.main import main

if __name__ == "__main__":
    main()
