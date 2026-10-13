"""Provider claude-code: the Claude Code CLI in print mode, as a subprocess.

Every test uses a fake runner: the real CLI is never started.
"""

import json
import subprocess
from pathlib import Path

import pytest

from runut.llm import SYSTEM_PROMPT, RunutError, Settings, cache_key, generate_draft, settings_from_env
from runut.schema import RunutDraft
from runut.sop import load_sop, split_sentences

SOP_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "sop"
ANSWER_JSON = (SOP_DIR / "reimbursement.answer.gemini.json").read_text()
ANSWER = RunutDraft.model_validate_json(ANSWER_JSON)
CC = Settings(provider="claude-code", model="sonnet", effort="high", timeout=90)


def envelope(**over):
    """The shape `claude -p --output-format json` prints."""
    data = {"type": "result", "subtype": "success", "is_error": False, "result": "",
            "structured_output": json.loads(ANSWER_JSON), "session_id": "sess-1",
            "usage": {"input_tokens": 1200, "output_tokens": 900}}
    data.update(over)
    return json.dumps(data)


class FakeRunner:
    """Stands in for the CLI: records each call and returns a saved reply."""

    def __init__(self, stdout="", returncode=0, stderr="", raises=None):
        self.calls, self.stdout, self.returncode, self.stderr, self.raises = [], stdout, returncode, stderr, raises

    def run(self, args, *, input, timeout, cwd, env):
        self.calls.append({"args": args, "input": input, "timeout": timeout, "cwd": cwd, "env": env,
                           "cwd_files": list(Path(cwd).iterdir())})
        if self.raises:
            raise self.raises
        return subprocess.CompletedProcess(args, self.returncode, self.stdout, self.stderr)


@pytest.fixture
def sentences():
    return split_sentences(load_sop(SOP_DIR / "reimbursement.txt"))


def ask(sentences, tmp_path, runner):
    return generate_draft(sentences, settings=CC, cache_dir=tmp_path, client=runner)


def test_settings_default_to_sonnet(monkeypatch):
    monkeypatch.setenv("RUNUT_PROVIDER", "claude-code")
    s = settings_from_env()
    assert (s.provider, s.model) == ("claude-code", "sonnet")
    monkeypatch.setenv("RUNUT_MODEL", "opus")
    assert settings_from_env().model == "opus"
    monkeypatch.setenv("RUNUT_MODEL", "gemini-3.6-flash")
    with pytest.raises(RunutError, match="RUNUT_MODEL"):
        settings_from_env()


def test_runs_print_mode_with_the_schema_and_no_tools(sentences, tmp_path):
    runner = FakeRunner(stdout=envelope())
    draft, cached = ask(sentences, tmp_path, runner)
    assert draft == ANSWER and not cached
    (call,) = runner.calls
    args = call["args"]
    assert args[:2] == ["claude", "-p"]
    flag = lambda name: args[args.index(name) + 1]  # noqa: E731
    assert flag("--model") == "sonnet"
    assert flag("--output-format") == "json"
    assert flag("--system-prompt") == SYSTEM_PROMPT
    assert json.loads(flag("--json-schema")) == RunutDraft.model_json_schema()
    assert flag("--tools") == ""  # no tools: an SOP is untrusted text and must not trigger actions
    assert "--strict-mcp-config" in args and "--no-session-persistence" in args
    assert "--bare" not in args  # --bare ignores the Pro-plan login
    assert call["timeout"] == 90


def test_the_prompt_asks_for_json_only_and_includes_the_schema(sentences, tmp_path):
    runner = FakeRunner(stdout=envelope())
    ask(sentences, tmp_path, runner)
    prompt = runner.calls[0]["input"]
    assert "K6: Jika dokumen sudah lengkap" in prompt
    assert "JSON only" in prompt
    assert json.dumps(RunutDraft.model_json_schema(), ensure_ascii=False) in prompt


def test_runs_in_an_empty_folder_without_api_keys(sentences, tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-should-not-be-used")
    monkeypatch.setenv("GEMINI_API_KEY", "AQ.not-for-the-cli")
    runner = FakeRunner(stdout=envelope())
    ask(sentences, tmp_path, runner)
    call = runner.calls[0]
    # An API key in the environment would make the CLI bill the API instead of the Pro plan.
    assert "ANTHROPIC_API_KEY" not in call["env"] and "GEMINI_API_KEY" not in call["env"]
    assert "PATH" in call["env"]
    assert call["cwd_files"] == []  # no CLAUDE.md, no project files to read


def test_reads_json_from_the_result_text_too(sentences, tmp_path):
    runner = FakeRunner(stdout=envelope(structured_output=None, result=f"```json\n{ANSWER_JSON}\n```"))
    draft, _ = ask(sentences, tmp_path, runner)
    assert draft == ANSWER


def test_invalid_json_is_a_clear_error_and_not_retried(sentences, tmp_path):
    runner = FakeRunner(stdout=envelope(structured_output=None, result='{"actors": ["Karyawan",'))
    with pytest.raises(RunutError, match="not valid JSON"):
        ask(sentences, tmp_path, runner)
    assert len(runner.calls) == 1
    assert not list(tmp_path.glob("*.json"))


def test_json_that_does_not_fit_the_schema_is_a_clear_error(sentences, tmp_path):
    runner = FakeRunner(stdout=envelope(structured_output={"actors": []}))
    with pytest.raises(RunutError, match="schema"):
        ask(sentences, tmp_path, runner)


def test_a_cli_error_says_what_to_do(sentences, tmp_path):
    runner = FakeRunner(returncode=1, stdout=envelope(
        is_error=True, structured_output=None,
        result="Failed to authenticate: OAuth session expired and could not be refreshed"))
    with pytest.raises(RunutError, match="claude.*log in"):
        ask(sentences, tmp_path, runner)


def test_output_that_is_not_json_at_all(sentences, tmp_path):
    runner = FakeRunner(returncode=2, stdout="", stderr="error: unknown option '--json-schema'\n")
    with pytest.raises(RunutError, match="unknown option"):
        ask(sentences, tmp_path, runner)


def test_time_limit(sentences, tmp_path):
    runner = FakeRunner(raises=subprocess.TimeoutExpired(cmd="claude", timeout=90))
    with pytest.raises(RunutError, match="within 90 s"):
        ask(sentences, tmp_path, runner)


def test_cli_not_installed(monkeypatch):
    from runut import claude_code

    monkeypatch.setattr(claude_code.shutil, "which", lambda name: None)
    with pytest.raises(RunutError, match="Claude Code CLI"):
        claude_code.make_client(timeout=90)


def test_cached_by_provider(sentences, tmp_path):
    ask(sentences, tmp_path, FakeRunner(stdout=envelope()))
    again = FakeRunner(stdout="must not run")
    draft, cached = ask(sentences, tmp_path, again)
    assert cached and draft == ANSWER and again.calls == []
    saved = json.loads(next(tmp_path.glob("*.json")).read_text())
    assert saved["provider"] == "claude-code" and saved["model"] == "sonnet"
    others = {cache_key(sentences, Settings("gemini", "gemini-3.6-flash", "high")),
              cache_key(sentences, Settings("anthropic", "claude-sonnet-5-5", "high"))}
    assert cache_key(sentences, CC) not in others


def test_the_same_checks_and_gap_rules_run_after_it(sentences, tmp_path):
    from runut.pipeline import run_sop

    r = run_sop((SOP_DIR / "reimbursement.txt").read_bytes(), filename="sop.txt", settings=CC,
                cache_dir=tmp_path, client=FakeRunner(stdout=envelope()))
    assert r.used == "ai"
    assert sorted(g.rule for g in r.draft.gaps if g.origin == "rule") == [
        "check_without_decision", "deadline_without_late_path", "inferred_actor"]


def test_web_app_shows_the_provider_and_model(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from runut.web import create_app

    monkeypatch.setenv("RUNUT_PROVIDER", "claude-code")
    config = TestClient(create_app(cache_dir=tmp_path), base_url="http://127.0.0.1").get("/api/config").json()
    assert (config["provider"], config["model"], config["warning"]) == ("claude-code", "sonnet", None)
