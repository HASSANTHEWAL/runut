"""What every provider returns, and the one error type Runut raises."""

from __future__ import annotations

from dataclasses import dataclass

from runut.schema import RunutDraft


class RunutError(Exception):
    """Generation failed; the message says why and what to do."""


@dataclass(frozen=True)
class Answer:
    draft: RunutDraft
    model: str
    request_id: str | None
    input_tokens: int | None
    output_tokens: int | None
