"""
main.py — Project root entry point.
Run: python main.py
"""

import sys
import os

# Ensure the project root is on sys.path
sys.path.insert(0, os.path.dirname(__file__))

from jarvis.main import main

if __name__ == "__main__":
    sys.exit(main())
