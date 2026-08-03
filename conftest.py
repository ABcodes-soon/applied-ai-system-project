"""Pytest configuration.

Ensures the project root is importable so ``care_advisor`` and ``pawpal_system``
can be imported from anywhere pytest runs.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
