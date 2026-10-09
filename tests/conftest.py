from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"


@pytest.fixture
def fixture_path():
    """fixture_path("checks/id02_good.bpmn") -> absolute Path."""
    return lambda rel: FIXTURES / rel
