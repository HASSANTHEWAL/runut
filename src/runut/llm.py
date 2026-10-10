"""Ask Claude to read the SOP, with structured outputs and a local cache.

- client.messages.parse() with the Pydantic schema as output_format: the
  API guarantees the JSON shape, the SDK returns a validated RunutDraft.
- No temperature: the 1.x SDK no longer accepts it, and Claude Sonnet 5.5
  rejects non-default sampling values. Repeatability comes from the cache.
- Each answer is saved in .runut-cache/<key>.json. The key is a hash of the
  numbered SOP sentences plus everything else that shapes the answer (model,
  effort, prompt, schema), so the same SOP gives the same BPMN and we do not
  pay twice, while a changed prompt never serves a stale answer.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import anthropic
from pydantic import ValidationError

from runut.schema import RunutDraft
from runut.sop import Sentence

DEFAULT_MODEL = "claude-sonnet-5-5"
DEFAULT_EFFORT = "high"
MAX_TOKENS = 16000
DEFAULT_CACHE_DIR = Path(".runut-cache")

SYSTEM_PROMPT = """\
You turn a Standard Operating Procedure (SOP) into a business process model.
The SOP is given as numbered sentences (K1, K2, ...). It may be in Bahasa
Indonesia or English; write every name, question, label and gap in the SOP's
language.

Model only what the SOP says:
- Every task, gateway and event cites the sentence IDs it comes from, using
  only IDs from the SOP.
- Tasks: one action each, named verb + object, at most 6 words (e.g.
  "Verifikasi Dokumen"). Split a sentence that describes two actions into
  two tasks. Each task's actor is one of the roles in actors, named as the
  SOP names them.
- Exactly one start event. Every path ends in an end event.
- An exclusive split asks a question that ends with "?". Label each of its
  outgoing flows with the answer, and mark exactly one of them as the
  default (the "otherwise" path).
- When branches meet again, or a step is repeated (a loop back to an
  earlier step), use a joining gateway of the same kind, with an empty
  question.
- If the SOP does not say what happens on a path (for example after a
  rejection), do not invent steps: end that path with an end event named
  after its outcome, cite the decision's sentence, and describe the missing
  information in gaps.
"""


class RunutError(Exception):
    """Generation failed; the message says why and what to do."""


@dataclass(frozen=True)
class Settings:
    model: str
    effort: str


def settings_from_env() -> Settings:
    return Settings(
        model=os.environ.get("RUNUT_MODEL") or DEFAULT_MODEL,
        effort=os.environ.get("RUNUT_EFFORT") or DEFAULT_EFFORT,
    )


def build_prompt(sentences: list[Sentence]) -> str:
    lines = "\n".join(f"{s.id}: {s.text}" for s in sentences)
    return f"SOP sentences:\n\n{lines}"


def cache_key(sentences: list[Sentence], settings: Settings) -> str:
    material = {
        "sentences": [[s.id, s.text] for s in sentences],
        "model": settings.model,
        "effort": settings.effort,
        "system": SYSTEM_PROMPT,
        "schema": RunutDraft.model_json_schema(),
    }
    return hashlib.sha256(json.dumps(material, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:32]


def _ask(client, sentences: list[Sentence], settings: Settings):
    try:
        response = client.messages.parse(
            model=settings.model,
            max_tokens=MAX_TOKENS,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": build_prompt(sentences)}],
            output_format=RunutDraft,
            output_config={"effort": settings.effort},
        )
    except anthropic.AuthenticationError as exc:
        raise RunutError("The API key was rejected. Check ANTHROPIC_API_KEY in .env.") from exc
    except anthropic.NotFoundError as exc:
        raise RunutError(f"Model '{settings.model}' was not found. Check RUNUT_MODEL.") from exc
    except anthropic.BadRequestError as exc:
        raise RunutError(f"The API rejected the request: {exc.message}") from exc
    except anthropic.RateLimitError as exc:
        raise RunutError("Rate limited by the API. Wait a minute and try again.") from exc
    except anthropic.APIStatusError as exc:
        raise RunutError(f"API error {exc.status_code}: {exc.message}") from exc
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
    return response


def generate_draft(
    sentences: list[Sentence],
    *,
    settings: Settings,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    client=None,
    fresh: bool = False,
) -> tuple[RunutDraft, bool]:
    """Return (draft, came_from_cache)."""
    key = cache_key(sentences, settings)
    path = Path(cache_dir) / f"{key}.json"
    if not fresh and path.exists():
        saved = json.loads(path.read_text(encoding="utf-8"))
        return RunutDraft.model_validate(saved["answer"]), True

    if client is None:
        # Only check that the variable is set; the SDK reads the value itself.
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise RunutError(
                "ANTHROPIC_API_KEY is not set and there is no saved answer for this SOP. "
                "Put the key in .env (see .env.example)."
            )
        client = anthropic.Anthropic()

    response = _ask(client, sentences, settings)
    draft: RunutDraft = response.parsed_output
    record = {
        "key": key,
        "model": response.model,
        "effort": settings.effort,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "request_id": getattr(response, "_request_id", None),
        "usage": {"input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens},
        "answer": draft.model_dump(mode="json"),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)  # atomic: a crash never leaves half a file in the cache
    return draft, False
