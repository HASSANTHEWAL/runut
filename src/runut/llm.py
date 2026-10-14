"""Ask an AI to read the SOP: Claude or Gemini, with a local answer cache.

RUNUT_PROVIDER picks the provider (anthropic, gemini or claude-code; default anthropic),
RUNUT_MODEL the model (default per provider). Both providers answer in the
same Pydantic schema, and the same checks run on every answer afterwards.

Each answer is saved in .runut-cache/<key>.json. The key is a hash of the
numbered SOP sentences plus everything else that shapes the answer
(provider, model, effort, prompt, schema). So the same SOP gives the same
BPMN and we do not pay twice, answers from different AIs never mix, and a
changed prompt never serves a stale answer.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from runut.answer import DEFAULT_TIMEOUT, RunutError
from pydantic import BaseModel

from runut.schema import RunutDraft
from runut.sop import Sentence

__all__ = ["RunutError", "Settings", "settings_from_env", "cache_key", "generate_draft"]

DEFAULT_MODELS = {"anthropic": "claude-sonnet-5-5", "gemini": "gemini-3.6-flash", "claude-code": "sonnet"}
DEFAULT_PROVIDER = "anthropic"
DEFAULT_EFFORT = "high"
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


@dataclass(frozen=True)
class Settings:
    provider: str  # "anthropic" | "gemini" | "claude-code"
    model: str
    effort: str    # Claude only
    timeout: float = DEFAULT_TIMEOUT  # seconds for one AI call (RUNUT_TIMEOUT)


def settings_from_env() -> Settings:
    provider = (os.environ.get("RUNUT_PROVIDER") or DEFAULT_PROVIDER).strip().lower()
    if provider not in DEFAULT_MODELS:
        raise RunutError(f"RUNUT_PROVIDER must be 'anthropic', 'gemini' or 'claude-code', not '{provider}'.")
    model = os.environ.get("RUNUT_MODEL") or DEFAULT_MODELS[provider]
    if not _model_fits(provider, model):
        raise RunutError(f"RUNUT_MODEL '{model}' is not a {provider} model; check RUNUT_PROVIDER and RUNUT_MODEL.")
    try:
        timeout = float(os.environ.get("RUNUT_TIMEOUT") or DEFAULT_TIMEOUT)
    except ValueError:
        raise RunutError("RUNUT_TIMEOUT must be a number of seconds, e.g. 240.") from None
    return Settings(provider=provider, model=model,
                    effort=os.environ.get("RUNUT_EFFORT") or DEFAULT_EFFORT, timeout=timeout)


def _model_fits(provider: str, model: str) -> bool:
    if provider == "claude-code":
        from runut.claude_code import is_model

        return is_model(model)  # an alias (sonnet, opus, haiku) or a full claude-... id
    return model.startswith({"anthropic": "claude-", "gemini": "gemini-"}[provider])


ANSWERS_NOTE = """\
Sentences J1, J2, ... are the process owner's answers to gaps that the SOP left
open. Use them exactly like SOP sentences: model what they say, and cite their
IDs on every element that comes from them. Do not report a gap that one of
them answers."""


def build_prompt(sentences: list[Sentence]) -> str:
    lines = "\n".join(f"{s.id}: {s.text}" for s in sentences)
    prompt = f"SOP sentences:\n\n{lines}"
    # Only when there are user answers (J...), so plain SOP prompts never change.
    if any(s.id.startswith("J") for s in sentences):
        prompt += f"\n\n{ANSWERS_NOTE}"
    return prompt


def cache_key(sentences: list[Sentence], settings: Settings) -> str:
    material = {
        "sentences": [[s.id, s.text] for s in sentences],
        "provider": settings.provider,
        "model": settings.model,
        # Effort only shapes Claude's answer; leaving it out for Gemini keeps one cache entry.
        "effort": settings.effort if settings.provider == "anthropic" else None,
        "system": SYSTEM_PROMPT,
        "schema": RunutDraft.model_json_schema(),
    }
    return hash_key(material)


def hash_key(material: dict) -> str:
    return hashlib.sha256(json.dumps(material, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:32]


def ask_structured(
    *,
    output: type[BaseModel],
    system: str,
    prompt: str,
    key: str,
    settings: Settings,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    client=None,
    fresh: bool = False,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[BaseModel, bool]:
    """Ask the configured provider for `output`, with the answer cache. Return (answer, came_from_cache)."""
    path = Path(cache_dir) / f"{key}.json"
    if not fresh and path.exists():
        saved = json.loads(path.read_text(encoding="utf-8"))
        return output.model_validate(saved["answer"]), True

    if settings.provider == "claude-code":
        from runut import claude_code

        answer = claude_code.ask(client or claude_code.make_client(timeout=settings.timeout),
                                 system=system, prompt=prompt, model=settings.model,
                                 timeout=settings.timeout, output=output)
    elif settings.provider == "gemini":
        from runut import gemini

        answer = gemini.ask(client or gemini.make_client(timeout=settings.timeout), system=system,
                            prompt=prompt, model=settings.model, timeout=settings.timeout, sleep=sleep,
                            output=output)
    else:
        from runut import claude

        answer = claude.ask(client or claude.make_client(timeout=settings.timeout), system=system,
                            prompt=prompt, model=settings.model, effort=settings.effort,
                            timeout=settings.timeout, output=output)

    record = {
        "key": key,
        "provider": settings.provider,
        "model": answer.model,
        "effort": settings.effort if settings.provider == "anthropic" else None,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "request_id": answer.request_id,
        "usage": {"input_tokens": answer.input_tokens, "output_tokens": answer.output_tokens},
        "answer": answer.draft.model_dump(mode="json"),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)  # atomic: a crash never leaves half a file in the cache
    return answer.draft, False


def generate_draft(
    sentences: list[Sentence],
    *,
    settings: Settings,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    client=None,
    fresh: bool = False,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[RunutDraft, bool]:
    """Return (draft, came_from_cache)."""
    return ask_structured(output=RunutDraft, system=SYSTEM_PROMPT, prompt=build_prompt(sentences),
                          key=cache_key(sentences, settings), settings=settings, cache_dir=cache_dir,
                          client=client, fresh=fresh, sleep=sleep)
