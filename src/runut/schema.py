"""The JSON shape the AI must answer in (structured outputs).

Every field is required: structured outputs allow at most 24 optional
fields and move optional fields to the end. "No value" is written as an
empty string or an empty list instead of null.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field
from pydantic.json_schema import SkipJsonSchema

# No `pattern` here on purpose: the SDK only checks patterns after the answer
# arrives, so one odd ID would throw away the whole (paid) answer. The rule is
# in the description, and runut.checks repairs or drops what breaks it.
ElementId = Annotated[str, Field(description="Letters, digits and underscore only, starting with a letter.")]
SentenceId = Annotated[str, Field(description="A sentence ID such as K3.")]

SOURCES = "IDs of the SOP sentences (K1, K2, ...) this comes from. Only IDs that appear in the SOP."


class Task(BaseModel):
    id: ElementId = Field(description="Unique ID, letters/digits/underscore, e.g. T_Verifikasi.")
    name: str = Field(description="Verb + object in the SOP's language, e.g. 'Verifikasi Dokumen'. At most 6 words.")
    actor: str = Field(description="Who does it: one of the names in actors.")
    source_sentences: list[SentenceId] = Field(description=SOURCES)
    # Ours, never in the AI's schema: set by the gap rules when the actor's
    # name is not in the source sentence ("disimpulkan, perlu konfirmasi").
    actor_inferred: SkipJsonSchema[bool] = False


class Gateway(BaseModel):
    id: ElementId = Field(description="Unique ID, e.g. G_Lengkap.")
    kind: Literal["exclusive", "parallel"]
    question: str = Field(description="For an exclusive split: the question it decides, ending with '?'. Empty for joins and parallel gateways.")
    source_sentences: list[SentenceId] = Field(description=SOURCES)


class Event(BaseModel):
    id: ElementId = Field(description="Unique ID, e.g. E_Mulai.")
    kind: Literal["start", "end"]
    name: str = Field(description="The state, e.g. 'Klaim diterima' (start) or 'Klaim dibayar' (end).")
    source_sentences: list[SentenceId] = Field(description=SOURCES)


class Flow(BaseModel):
    source: ElementId = Field(description="ID of the element the arrow leaves.")
    target: ElementId = Field(description="ID of the element the arrow enters.")
    label: str = Field(description="For a branch of an exclusive split: the answer, e.g. 'Ya' / 'Tidak'. Otherwise empty.")
    is_default: bool = Field(description="True for exactly one branch of each exclusive split: the 'otherwise' path.")


class Gap(BaseModel):
    description: str = Field(description="What the SOP does not say, in the SOP's language.")
    source_sentences: list[SentenceId] = Field(description=SOURCES)
    # Ours, never in the AI's schema (so cached answers keep their key):
    # who found the gap ("ai" or "rule") and which rule did.
    origin: SkipJsonSchema[Literal["ai", "rule"]] = "ai"
    rule: SkipJsonSchema[str | None] = None
    # The user's answer that closed this gap ("J1"), or None while it is open.
    answered_by: SkipJsonSchema[str | None] = None


class RunutDraft(BaseModel):
    """A process read from an SOP. Our code turns it into BPMN XML."""

    actors: list[str] = Field(description="Roles that perform tasks; one lane each.")
    tasks: list[Task]
    gateways: list[Gateway]
    events: list[Event]
    flows: list[Flow]
    gaps: list[Gap] = Field(description="Things the SOP leaves open. Never invent steps to fill them.")
