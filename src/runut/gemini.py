"""Provider: Gemini API free tier (Google AI Studio), with structured output.

Follows https://ai.google.dev/gemini-api/docs/structured-output: the
Interactions API with response_format = JSON + our Pydantic schema, then
RunutDraft.model_validate_json(output_text).

Free tier limits: on "too many requests" (HTTP 429) we wait for the delay
Google suggests (or 30 s), retry once, then stop. The SDK's own 429 retries
are switched off, otherwise one 429 turns into up to 4 hidden requests.

Free tier: Google may use the text sent here to improve its products.
"""

from __future__ import annotations

import os
import re
import sys
import time
from typing import Callable

from pydantic import BaseModel, ValidationError

from runut.answer import DEFAULT_TIMEOUT, Answer, RunutError
from runut.progress import waiting
from runut.schema import RunutDraft

WARNING = ("Free tier: Google may use this text to improve its products. "
           "Use only sample or public SOPs, never confidential ones.")
DEFAULT_WAIT = 30   # seconds, when Google suggests no delay
MAX_WAIT = 60       # a longer suggested delay means the daily quota is used up


def client_options(*, timeout: float):
    from google.genai import types

    return types.HttpOptions(
        timeout=int(timeout * 1000),  # milliseconds; one attempt, never retried on timeout
        # Retry server errors only; 429 is handled below, exactly once.
        retry_options=types.HttpRetryOptions(http_status_codes=[500, 502, 503, 504]),
    )


def make_client(*, timeout: float):
    # Only check that the variable is set. We pass it on explicitly, because
    # the SDK would otherwise prefer GOOGLE_API_KEY if that is also set.
    # The SDK sends any key, including the new "AQ." auth keys, in the
    # x-goog-api-key header, as the "Using Gemini API keys" docs describe.
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RunutError(
            "GEMINI_API_KEY is not set and there is no saved answer for this SOP. "
            "Put the key in .env (see .env.example)."
        )
    from google import genai

    return genai.Client(api_key=key, http_options=client_options(timeout=timeout))


def _status(exc: Exception) -> int | None:
    return getattr(exc, "status_code", None) or getattr(exc, "code", None)


def _suggested_wait(exc: Exception) -> float | None:
    """Google's RetryInfo.retryDelay ("7s") from the error body, if any."""
    body = getattr(exc, "body", None) or getattr(exc, "details", None) or {}
    details = body.get("error", {}).get("details", []) if isinstance(body, dict) else []
    for d in details:
        match = re.fullmatch(r"(\d+(?:\.\d+)?)s", str(d.get("retryDelay", "")))
        if match:
            return float(match.group(1))
    return None


def _call(client, *, system: str, prompt: str, model: str, output: type[BaseModel] = RunutDraft):
    return client.interactions.create(
        model=model,
        input=prompt,
        system_instruction=system,
        response_format={"type": "text", "mime_type": "application/json",
                         "schema": output.model_json_schema()},
        store=False,
    )


def _explain(exc: Exception, model: str, timeout: float) -> RunutError:
    if "Timeout" in type(exc).__name__:
        return RunutError(
            f"Gemini did not answer within {timeout:g} s. It may be busy: try again in a few "
            "minutes, or allow more time with RUNUT_TIMEOUT (seconds)."
        )
    status = _status(exc)
    if status in (401, 403):
        return RunutError("The Gemini API key was rejected. Check GEMINI_API_KEY in .env.")
    if status == 404:
        return RunutError(f"Gemini model '{model}' was not found. Check RUNUT_MODEL.")
    if status == 400:
        return RunutError(f"Gemini rejected the request: {exc}")
    if status:
        return RunutError(f"Gemini API error {status}: {exc}")
    return RunutError(f"Could not reach the Gemini API ({type(exc).__name__}). Check the internet connection.")


def ask(client, *, system: str, prompt: str, model: str, timeout: float = DEFAULT_TIMEOUT,
        sleep: Callable[[float], None] = time.sleep, output: type[BaseModel] = RunutDraft) -> Answer:
    try:
        try:
            with waiting("Gemini", limit=timeout):
                interaction = _call(client, system=system, prompt=prompt, model=model, output=output)
        except Exception as exc:
            if _status(exc) != 429:
                raise
            wait = _suggested_wait(exc)
            if wait is not None and wait > MAX_WAIT:
                raise RunutError(
                    "The Gemini free tier daily limit is used up (Google suggests waiting "
                    f"{wait / 3600:.1f} h). It resets at midnight Pacific time; try again then."
                ) from exc
            wait = DEFAULT_WAIT if wait is None else wait
            print(f"Gemini: too many requests (free tier limit). Waiting {wait:g} s, then trying once more...",
                  file=sys.stderr)
            sleep(wait)
            try:
                with waiting("Gemini", limit=timeout):
                    interaction = _call(client, system=system, prompt=prompt, model=model, output=output)
            except Exception as again:
                if _status(again) == 429:
                    raise RunutError(
                        "Gemini still says too many requests after one retry: the free tier limit is "
                        "reached. Wait a few minutes (per-minute limit) or until tomorrow (daily limit), "
                        "then run the same command again."
                    ) from again
                raise
    except RunutError:
        raise
    except Exception as exc:
        raise _explain(exc, model, timeout) from exc

    if interaction.status != "completed":
        problems = "; ".join(str(e) for e in (getattr(interaction, "errors", None) or []))
        raise RunutError(f"Gemini did not finish (status: {interaction.status}). {problems}".strip())
    try:
        draft = output.model_validate_json(interaction.output_text or "")
    except ValidationError as exc:
        raise RunutError(f"The Gemini answer did not match the schema: {exc.error_count()} problem(s).") from exc
    usage = getattr(interaction, "usage", None)
    return Answer(
        draft=draft,
        model=getattr(interaction, "model", None) or model,
        request_id=getattr(interaction, "id", None),
        input_tokens=getattr(usage, "total_input_tokens", None),
        output_tokens=getattr(usage, "total_output_tokens", None),
    )
