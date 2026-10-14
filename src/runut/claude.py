"""Provider: Claude (Anthropic API), with structured outputs.

client.messages.parse() with the Pydantic schema as output_format: the API
guarantees the JSON shape, the SDK returns a validated RunutDraft.
No temperature: the 1.x SDK no longer accepts it, and Claude Sonnet 5.5
rejects non-default sampling values. Repeatability comes from the cache.
"""

from __future__ import annotations

import os

import anthropic
from pydantic import BaseModel, ValidationError

from runut.answer import DEFAULT_TIMEOUT, Answer, RunutError
from runut.progress import waiting
from runut.schema import RunutDraft

MAX_TOKENS = 16000


def make_client(*, timeout: float):
    # Only check that the variable is set; the SDK reads the value itself.
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise RunutError(
            "ANTHROPIC_API_KEY is not set and there is no saved answer for this SOP. "
            "Put the key in .env (see .env.example), or use RUNUT_PROVIDER=gemini."
        )
    return anthropic.Anthropic(timeout=timeout)


def ask(client, *, system: str, prompt: str, model: str, effort: str, timeout: float = DEFAULT_TIMEOUT,
        output: type[BaseModel] = RunutDraft) -> Answer:
    try:
        with waiting("Claude", limit=timeout):
            response = client.messages.parse(
                model=model,
                max_tokens=MAX_TOKENS,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_format=output,
                output_config={"effort": effort},
            )
    except anthropic.AuthenticationError as exc:
        raise RunutError("The API key was rejected. Check ANTHROPIC_API_KEY in .env.") from exc
    except anthropic.NotFoundError as exc:
        raise RunutError(f"Model '{model}' was not found. Check RUNUT_MODEL.") from exc
    except anthropic.BadRequestError as exc:
        raise RunutError(f"The API rejected the request: {exc.message}") from exc
    except anthropic.RateLimitError as exc:
        raise RunutError("Rate limited by the API. Wait a minute and try again.") from exc
    except anthropic.APIStatusError as exc:
        raise RunutError(f"API error {exc.status_code}: {exc.message}") from exc
    except anthropic.APITimeoutError as exc:
        raise RunutError(f"Claude did not answer within {timeout:g} s. Try again, or allow more time "
                         "with RUNUT_TIMEOUT (seconds).") from exc
    except anthropic.APIConnectionError as exc:
        raise RunutError("Could not reach the Claude API. Check the internet connection.") from exc
    except ValidationError as exc:
        raise RunutError(f"The answer did not match the schema: {exc.error_count()} problem(s).") from exc

    if response.stop_reason == "refusal":
        details = getattr(response, "stop_details", None)
        category = getattr(details, "category", None) or "unknown"
        raise RunutError(f"Claude refused this SOP (category: {category}). Nothing was saved.")
    if response.stop_reason == "max_tokens":
        raise RunutError(f"The answer was cut off at max_tokens ({MAX_TOKENS}); the SOP may be too long for one call.")
    if response.parsed_output is None:
        raise RunutError(f"No structured answer came back (stop_reason: {response.stop_reason}).")
    return Answer(
        draft=response.parsed_output,
        model=response.model,
        request_id=getattr(response, "_request_id", None),
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
    )
