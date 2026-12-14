"""
conftest.py — pytest configuration for Day 1.

Ensures that when test_solution.py loads solution/solution.py and registers it
in sys.modules as 'day_01_llm_api_foundation.solution', the parent module
object also gets the 'solution' attribute so that unittest.mock patch()
can resolve dotted names like 'day_01_llm_api_foundation.solution.call_openai'.
"""
import sys
import importlib
from pathlib import Path


def pytest_configure(config):
    """Attach loaded sub-modules as attributes on their parent packages."""
    pass


def pytest_collection_finish(session):
    """After collection, fix up sys.modules parents for dynamic loads."""
    _patch_parent_modules()


def _patch_parent_modules():
    for key, mod in list(sys.modules.items()):
        if "." in key:
            parent_key, _, child_name = key.rpartition(".")
            parent = sys.modules.get(parent_key)
            if parent is not None and not hasattr(parent, child_name):
                setattr(parent, child_name, mod)
