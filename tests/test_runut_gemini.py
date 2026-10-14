import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from runut.llm import RunutError, Settings, cache_key, generate_draft
from runut.schema import RunutDraft
from runut.sop import load_sop, split_sentences

SOP_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "sop"
ANSWER_JSON = (SOP_DIR / "reimbursement.answer.json").read_text()
ANSWER = RunutDraft.model_validate_json(ANSWER_JSON)
GEMINI = Settings(provider="gemini", model="gemini-3.6-flash", effort="high")


class TooManyRequests(Exception):
    """Shaped like the SDK's RateLimitError: status_code 429 and a JSON body."""

    def __init__(self, retry_delay: str | None = "7s"):
        super().__init__("Error code: 429")
        self.status_code = 429
        details = [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": retry_delay}] if retry_delay else []
        self.body = {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "details": details}}


class FakeGemini:
    """Stands in for google.genai.Client(): each call takes the next reply."""

    def __init__(self, *replies):
        self.calls, self.replies = [], list(replies)
        self.interactions = SimpleNamespace(create=self._create)

    def _create(self, **kw):
        self.calls.append(kw)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def done(text=ANSWER_JSON, status="completed"):
    return SimpleNamespace(status=status, output_text=text, model="gemini-3.6-flash", id="int_test",
                           errors=None, usage=SimpleNamespace(total_input_tokens=1500, total_output_tokens=800))


@pytest.fixture
def sentences():
    return split_sentences(load_sop(SOP_DIR / "reimbursement.txt"))


def test_calls_the_interactions_api_with_our_schema(sentences, tmp_path):
    client = FakeGemini(done())
    draft, cached = generate_draft(sentences, settings=GEMINI, cache_dir=tmp_path, client=client)
    assert draft == ANSWER and not cached
    (call,) = client.calls
    assert call["model"] == "gemini-3.6-flash"
    assert call["response_format"] == {"type": "text", "mime_type": "application/json",
                                       "schema": RunutDraft.model_json_schema()}
    assert call["store"] is False  # do not keep the conversation on Google's side
    assert "Every task, gateway and event cites" in call["system_instruction"]
    assert "K6: Jika dokumen sudah lengkap" in call["input"]
    saved = json.loads(next(tmp_path.glob("*.json")).read_text())
    assert saved["provider"] == "gemini" and saved["usage"]["output_tokens"] == 800


def test_answers_from_different_providers_never_mix(sentences):
    claude = Settings(provider="anthropic", model="claude-sonnet-5-5", effort="high")
    assert cache_key(sentences, GEMINI) != cache_key(sentences, claude)


def test_too_many_requests_waits_and_retries_once(sentences, tmp_path):
    waits = []
    client = FakeGemini(TooManyRequests("7s"), done())
    draft, _ = generate_draft(sentences, settings=GEMINI, cache_dir=tmp_path, client=client, sleep=waits.append)
    assert draft == ANSWER
    assert waits == [7] and len(client.calls) == 2


def test_without_a_suggested_delay_it_waits_30_seconds(sentences, tmp_path):
    waits = []
    client = FakeGemini(TooManyRequests(None), done())
    generate_draft(sentences, settings=GEMINI, cache_dir=tmp_path, client=client, sleep=waits.append)
    assert waits == [30]


def test_too_many_requests_twice_stops_with_a_clear_message(sentences, tmp_path):
    waits = []
    client = FakeGemini(TooManyRequests("7s"), TooManyRequests("7s"))
    with pytest.raises(RunutError, match="free tier limit"):
        generate_draft(sentences, settings=GEMINI, cache_dir=tmp_path, client=client, sleep=waits.append)
    assert len(client.calls) == 2 and waits == [7]
    assert not list(tmp_path.glob("*.json"))


def test_daily_quota_does_not_wait_at_all(sentences, tmp_path):
    waits = []
    client = FakeGemini(TooManyRequests("43200s"))
    with pytest.raises(RunutError, match="daily"):
        generate_draft(sentences, settings=GEMINI, cache_dir=tmp_path, client=client, sleep=waits.append)
    assert waits == [] and len(client.calls) == 1


def test_incomplete_answer_is_an_error(sentences, tmp_path):
    with pytest.raises(RunutError, match="incomplete"):
        generate_draft(sentences, settings=GEMINI, cache_dir=tmp_path,
                       client=FakeGemini(done(text='{"actors": [', status="incomplete")))


def test_answer_that_does_not_fit_the_schema_is_an_error(sentences, tmp_path):
    with pytest.raises(RunutError, match="schema"):
        generate_draft(sentences, settings=GEMINI, cache_dir=tmp_path,
                       client=FakeGemini(done(text='{"actors": []}')))


class APITimeoutError(Exception):
    """Same class name the SDK raises when the time limit runs out."""


def test_time_limit_is_a_clear_error_not_a_hang(sentences, tmp_path):
    with pytest.raises(RunutError, match="within 240 s"):
        generate_draft(sentences, settings=GEMINI, cache_dir=tmp_path, client=FakeGemini(APITimeoutError()))
    assert not list(tmp_path.glob("*.json"))


def test_says_it_is_waiting_for_gemini(sentences, tmp_path, capsys):
    generate_draft(sentences, settings=GEMINI, cache_dir=tmp_path, client=FakeGemini(done()))
    assert "Waiting for Gemini" in capsys.readouterr().err


def test_client_options_have_the_time_limit_and_no_429_retry():
    from runut.gemini import client_options

    options = client_options(timeout=90)
    assert options.timeout == 90_000  # milliseconds
    assert 429 not in options.retry_options.http_status_codes


def test_missing_gemini_key_is_a_clear_error(sentences, tmp_path):
    with pytest.raises(RunutError, match="GEMINI_API_KEY"):
        generate_draft(sentences, settings=GEMINI, cache_dir=tmp_path)
