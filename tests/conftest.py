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
    for key in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "RUNUT_PROVIDER", "RUNUT_MODEL"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr("runut.cli.load_dotenv", lambda *a, **k: False, raising=False)

    def no_real_cli(self, *a, **k):
        raise AssertionError("a test tried to start the real Claude Code CLI")

    monkeypatch.setattr("runut.claude_code.CliRunner.run", no_real_cli)
