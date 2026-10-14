import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from runut.llm import RunutError, Settings, cache_key, generate_draft, settings_from_env
from runut.schema import RunutDraft
from runut.sop import load_sop, split_sentences

SOP_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "sop"
ANSWER = RunutDraft.model_validate_json((SOP_DIR / "reimbursement.answer.json").read_text())


class FakeClient:
    """Stands in for anthropic.Anthropic(): records calls, returns a saved answer."""

    def __init__(self, stop_reason="end_turn", parsed=ANSWER):
        self.calls = []
        reply = SimpleNamespace(
            parsed_output=parsed, stop_reason=stop_reason, stop_details=None,
            model="claude-sonnet-5-5", _request_id="req_test",
            usage=SimpleNamespace(input_tokens=1200, output_tokens=900),
        )
        self.messages = SimpleNamespace(parse=lambda **kw: self.calls.append(kw) or reply)


class NoCallClient:
    messages = SimpleNamespace(parse=lambda **kw: pytest.fail("the API must not be called"))


@pytest.fixture
def sentences():
    return split_sentences(load_sop(SOP_DIR / "reimbursement.txt"))


SETTINGS = Settings(provider="anthropic", model="claude-sonnet-5-5", effort="high")


def test_settings_default_to_claude_sonnet_and_can_be_overridden(monkeypatch):
    monkeypatch.delenv("RUNUT_EFFORT", raising=False)
    assert settings_from_env() == Settings(provider="anthropic", model="claude-sonnet-5-5", effort="high")
    monkeypatch.setenv("RUNUT_MODEL", "claude-opus-5-5")
    monkeypatch.setenv("RUNUT_EFFORT", "medium")
    assert settings_from_env() == Settings(provider="anthropic", model="claude-opus-5-5", effort="medium")


def test_time_limit_defaults_to_240_seconds(monkeypatch):
    assert settings_from_env().timeout == 240
    monkeypatch.setenv("RUNUT_TIMEOUT", "120")
    assert settings_from_env().timeout == 120


def test_every_provider_uses_the_same_default_time_limit():
    import inspect

    from runut import claude, claude_code, gemini
    from runut.llm import Settings

    assert Settings("gemini", "gemini-3.6-flash", "high").timeout == 240
    for module in (claude, gemini, claude_code):
        assert inspect.signature(module.ask).parameters["timeout"].default == 240, module.__name__


def test_gemini_provider_defaults_to_a_free_tier_flash_model(monkeypatch):
    monkeypatch.setenv("RUNUT_PROVIDER", "gemini")
    assert settings_from_env().model == "gemini-3.6-flash"


def test_unknown_provider_or_mismatched_model_is_an_error(monkeypatch):
    monkeypatch.setenv("RUNUT_PROVIDER", "openai")
    with pytest.raises(RunutError, match="RUNUT_PROVIDER"):
        settings_from_env()
    monkeypatch.setenv("RUNUT_PROVIDER", "gemini")
    monkeypatch.setenv("RUNUT_MODEL", "claude-sonnet-5-5")
    with pytest.raises(RunutError, match="RUNUT_MODEL"):
        settings_from_env()


def test_calls_structured_outputs_without_temperature(sentences, tmp_path):
    client = FakeClient()
    draft, cached = generate_draft(sentences, settings=SETTINGS, cache_dir=tmp_path, client=client)
    assert draft == ANSWER and not cached
    (call,) = client.calls
    assert call["model"] == "claude-sonnet-5-5"
    assert call["output_format"] is RunutDraft
    assert call["output_config"] == {"effort": "high"}
    assert "temperature" not in call  # Sonnet 5.5 rejects non-default sampling values
    prompt = call["messages"][0]["content"]
    assert "K6: Jika dokumen sudah lengkap" in prompt


def test_answer_is_cached_by_sop_and_settings(sentences, tmp_path):
    generate_draft(sentences, settings=SETTINGS, cache_dir=tmp_path, client=FakeClient())
    (saved,) = tmp_path.glob("*.json")
    assert saved.stem == cache_key(sentences, SETTINGS)
    meta = json.loads(saved.read_text())
    assert meta["model"] == "claude-sonnet-5-5" and meta["usage"]["output_tokens"] == 900
    # Same SOP, same settings: served from the cache, no API call.
    draft, cached = generate_draft(sentences, settings=SETTINGS, cache_dir=tmp_path, client=NoCallClient())
    assert cached and draft == ANSWER


def test_fresh_skips_the_cache(sentences, tmp_path):
    generate_draft(sentences, settings=SETTINGS, cache_dir=tmp_path, client=FakeClient())
    client = FakeClient()
    _, cached = generate_draft(sentences, settings=SETTINGS, cache_dir=tmp_path, client=client, fresh=True)
    assert not cached and len(client.calls) == 1


def test_other_text_or_model_gets_another_key(sentences):
    other_model = Settings(provider="anthropic", model="claude-opus-5-5", effort="high")
    edited = split_sentences(load_sop(SOP_DIR / "reimbursement.txt").replace("7 hari", "14 hari"))
    keys = {cache_key(sentences, SETTINGS), cache_key(sentences, other_model), cache_key(edited, SETTINGS)}
    assert len(keys) == 3


def test_refusal_is_an_error_and_is_not_cached(sentences, tmp_path):
    with pytest.raises(RunutError, match="refused"):
        generate_draft(sentences, settings=SETTINGS, cache_dir=tmp_path,
                       client=FakeClient(stop_reason="refusal", parsed=None))
    assert not list(tmp_path.glob("*.json"))


def test_cut_off_answer_is_an_error(sentences, tmp_path):
    with pytest.raises(RunutError, match="max_tokens"):
        generate_draft(sentences, settings=SETTINGS, cache_dir=tmp_path,
                       client=FakeClient(stop_reason="max_tokens", parsed=None))


def test_missing_api_key_is_a_clear_error(sentences, tmp_path):
    with pytest.raises(RunutError, match="ANTHROPIC_API_KEY"):
        generate_draft(sentences, settings=SETTINGS, cache_dir=tmp_path)
