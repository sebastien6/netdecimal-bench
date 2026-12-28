"""Fixtures of the tests of the tools: a seeded random generator, and the tool folders on the import path (the scripts import each other by name)."""

import random
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parent
for folder in (TOOLS, TOOLS / "live_oracle", TOOLS / "parity", TOOLS / "wire_oracle"):
    sys.path.insert(0, str(folder))


@pytest.fixture
def make_rng() -> Callable[[int], random.Random]:
    """Build a generator for a given seed."""
    return random.Random
