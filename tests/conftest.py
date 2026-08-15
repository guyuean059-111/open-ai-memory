import os
import sys

import pytest

# Make the package importable without installation.
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
sys.path.insert(0, SRC)


@pytest.fixture
def backend_kinds():
    return ["sqlite", "json"]
