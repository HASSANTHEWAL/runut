"""User answers to gaps: each one becomes a source sentence J1, J2, ...

An answer is kept with who gave it and when (the audit trail). The model is
then regenerated from the SOP plus these sentences, so new elements can cite
J-IDs exactly like K-IDs, and the gap it answers is marked "dijawab".
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from runut.schema import Gap, RunutDraft
from runut.sop import Sentence


@dataclass(frozen=True)
class UserAnswer:
    id: str                    # "J1"
    gap_id: str                # the gap's id when it was answered ("C2")
    gap_sources: list[str]     # its source sentences ("K13")
    gap_origin: str            # "ai" | "rule"
    gap_rule: str | None
    gap_description: str
    question: str
    answer: str
    choice: str                # "option" (one of the AI's options) | "other" ("Lainnya", typed)
    by: str                    # who answered
    at: datetime               # when (UTC)
    # Filled in once the model is rebuilt with this answer:
    score_before: int | None = None   # Clarity score before this answer
    score_after: int | None = None    # ... and after it
    elements: tuple[dict, ...] = ()   # elements citing this J-id then: {id, name, kind}

    def to_dict(self) -> dict:
        return {"id": self.id, "gap_id": self.gap_id, "gap_sources": list(self.gap_sources),
                "gap_origin": self.gap_origin, "gap_rule": self.gap_rule,
                "gap_description": self.gap_description, "question": self.question,
                "answer": self.answer, "choice": self.choice, "by": self.by,
                "at": self.at.isoformat(timespec="seconds"),
                "score_before": self.score_before, "score_after": self.score_after,
                "elements": [dict(e) for e in self.elements]}


def next_answer_id(answers: list[UserAnswer] | tuple[UserAnswer, ...]) -> str:
    return f"J{len(answers) + 1}"


def answer_sentence(a: UserAnswer) -> Sentence:
    where = ", ".join(a.gap_sources) or a.gap_id
    return Sentence(id=a.id, text=f"Jawaban pengguna untuk celah {where}: {a.question} {a.answer}")


def close_answered(draft: RunutDraft, answers) -> RunutDraft:
    """Mark the gaps that an answer closes. A regenerated model may raise the same
    gap again (same origin and rule, about the same sentence): that one is closed too.
    It may also drop the gap (the prompt tells it to): then the answered gap is put
    back, marked, so the user still sees "dijawab J1"."""
    if not answers:
        return draft
    gaps, used = [], set()
    for g in draft.gaps:
        if g.answered_by is None:
            match = next((a for a in answers if a.gap_origin == g.origin and a.gap_rule == g.rule
                          and set(a.gap_sources) & set(g.source_sentences)), None)
            if match:
                g = g.model_copy(update={"answered_by": match.id})
        if g.answered_by:
            used.add(g.answered_by)
        gaps.append(g)
    for a in answers:
        if a.id not in used:
            gaps.append(Gap(description=a.gap_description, source_sentences=list(a.gap_sources),
                            origin=a.gap_origin, rule=a.gap_rule, answered_by=a.id))
    return draft.model_copy(update={"gaps": gaps})
