"""What every provider returns, and the one error type Runut raises."""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel


# Seconds one AI call may take (RUNUT_TIMEOUT). A full SOP answer can take
# several minutes; a stuck call still stops with a message instead of hanging.
DEFAULT_TIMEOUT = 240


class RunutError(Exception):
    """Generation failed; the message says why and what to do."""


@dataclass(frozen=True)
class Answer:
    draft: BaseModel  # the parsed answer: a RunutDraft, or another output model (e.g. gap questions)
    model: str
    request_id: str | None
    input_tokens: int | None
    output_tokens: int | None
