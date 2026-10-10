from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"


@pytest.fixture
def fixture_path():
    """fixture_path("checks/id02_good.bpmn") -> absolute Path."""
    return lambda rel: FIXTURES / rel


@pytest.fixture(autouse=True)
def _no_real_api(monkeypatch, request):
    """No test may reach the real Claude API, except ones marked `live`.

    Removes the API key from the environment and stops the CLI from loading
    .env, so a test that forgets the cache fails loudly instead of paying.
    """
    if request.node.get_closest_marker("live"):
        return
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr("runut.cli.load_dotenv", lambda *a, **k: False, raising=False)
