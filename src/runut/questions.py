"""Gap questions: each open gap becomes a short multiple-choice question.

The same provider setting answers in the GapQuestions schema. The schema has
no way to recommend or pre-select an option: the user always chooses. The
app adds the last option "Lainnya" (with a text box) itself, so options the
AI calls "Lainnya" are dropped. Unknown gap ids are dropped, like any ID the
AI makes up.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from pydantic import BaseModel, Field

from runut.llm import DEFAULT_CACHE_DIR, Settings, ask_structured, hash_key
from runut.schema import Gap
from runut.sop import Sentence

MAX_OPTIONS = 3
OTHER_WORDS = ("lainnya", "lain-lain", "yang lain", "other", "others", "something else")

QUESTION_SYSTEM = """\
You help a process owner close the gaps in a Standard Operating Procedure (SOP).
For each open gap, write one short question in the SOP's language, and 2 or 3
short, distinct answer options. Each option is a realistic way to close the
gap that fits what the SOP says; never contradict the SOP. Do not mark, rank
or recommend any option, and do not add an "other" option: the app adds its own.
"""


class GapQuestion(BaseModel):
    gap_id: str = Field(description="The gap's id, exactly as given (e.g. C3f9a2b).")
    question: str = Field(description="One short question in the SOP's language.")
    options: list[str] = Field(description="2 or 3 short, distinct answer options. No 'other' option.")


class GapQuestions(BaseModel):
    questions: list[GapQuestion]


def gap_id(g: Gap) -> str:
    """A stable id from what the gap is, not where it is in the list: after the
    model is regenerated the list changes, and an answer must never land on
    another gap. The same gap keeps its id; a reworded gap is a new gap."""
    text = "|".join([g.origin, g.rule or "", ",".join(g.source_sentences), g.description])
    return "C" + hashlib.sha256(text.encode()).hexdigest()[:6]


def gap_ids(gaps: list[Gap]) -> list[tuple[str, Gap]]:
    out, seen = [], set()
    for g in gaps:
        gid = gap_id(g)
        while gid in seen:  # the same gap twice in one list
            gid += "x"
        seen.add(gid)
        out.append((gid, g))
    return out


def _prompt(gaps: list[tuple[str, Gap]], sentences: list[Sentence]) -> str:
    sop = "\n".join(f"{s.id}: {s.text}" for s in sentences)
    open_gaps = "\n".join(f"{gid} [{', '.join(g.source_sentences)}]: {g.description}" for gid, g in gaps)
    return f"SOP sentences:\n\n{sop}\n\nOpen gaps:\n\n{open_gaps}"


def _clean_options(options: list[str]) -> list[str]:
    out: list[str] = []
    for o in options:
        o = " ".join(o.split())
        low = o.casefold().rstrip(".:")
        if not o or low in OTHER_WORDS or low.startswith("lainnya") or o.casefold() in (x.casefold() for x in out):
            continue
        out.append(o)
    return out[:MAX_OPTIONS]


def ask_gap_questions(
    gaps: list[Gap],
    sentences: list[Sentence],
    *,
    settings: Settings,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    client=None,
    fresh: bool = False,
) -> list[GapQuestion]:
    open_gaps = [(gid, g) for gid, g in gap_ids(gaps) if g.answered_by is None]
    if not open_gaps:
        return []
    key = hash_key({
        "kind": "gap_questions",
        "sentences": [[s.id, s.text] for s in sentences],
        "gaps": [[gid, g.source_sentences, g.description] for gid, g in open_gaps],
        "provider": settings.provider, "model": settings.model,
        "effort": settings.effort if settings.provider == "anthropic" else None,
        "system": QUESTION_SYSTEM, "schema": GapQuestions.model_json_schema(),
    })
    reply, _ = ask_structured(output=GapQuestions, system=QUESTION_SYSTEM, prompt=_prompt(open_gaps, sentences),
                              key=key, settings=settings, cache_dir=cache_dir, client=client, fresh=fresh)
    valid = {gid for gid, _ in open_gaps}
    out, seen = [], set()
    for q in reply.questions:
        if q.gap_id not in valid or q.gap_id in seen or not q.question.strip():
            continue
        seen.add(q.gap_id)
        out.append(GapQuestion(gap_id=q.gap_id, question=" ".join(q.question.split()),
                               options=_clean_options(q.options)))
    return out
