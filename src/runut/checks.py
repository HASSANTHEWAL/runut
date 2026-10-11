"""Our own checks on the AI's answer, after structured outputs.

Structured outputs guarantee the shape of the JSON, not its meaning. These
checks make sure every link is real: each source sentence exists in the
SOP, and each flow connects two elements that exist. Anything that fails
is dropped and reported as a gap, so nothing disappears silently.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from runut.schema import Gap, RunutDraft
from runut.sop import Sentence


@dataclass(frozen=True)
class CleanResult:
    draft: RunutDraft
    dropped: list[str]  # one line per removed item, for the command line


def _real(ids: list[str], valid: set[str], where: str, dropped: list[str]) -> list[str]:
    kept = []
    for sid in ids:
        if sid in valid and sid not in kept:
            kept.append(sid)
        elif sid not in valid:
            dropped.append(f"{where}: sentence {sid} is not in the SOP")
    return kept


XML_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


def _repair_ids(draft: RunutDraft, dropped: list[str]) -> RunutDraft:
    """Give every element an ID that is valid in XML, and make flows follow."""
    elements = [*draft.tasks, *draft.gateways, *draft.events]
    taken = {e.id for e in elements}
    renamed: dict[str, str] = {}
    for e in elements:
        if XML_ID.match(e.id) or e.id in renamed:
            continue
        new = re.sub(r"[^A-Za-z0-9_]", "_", e.id.strip())
        new = new if XML_ID.match(new) else f"E_{new}"
        while new in taken:
            new += "_x"
        taken.add(new)
        renamed[e.id] = new
        dropped.append(f"{e.id!r}: not a valid ID, renamed to {new}")
    if not renamed:
        return draft

    def fix(items):
        return [i.model_copy(update={"id": renamed.get(i.id, i.id)}) for i in items]

    return draft.model_copy(update={
        "tasks": fix(draft.tasks), "gateways": fix(draft.gateways), "events": fix(draft.events),
        "flows": [f.model_copy(update={"source": renamed.get(f.source, f.source),
                                       "target": renamed.get(f.target, f.target)})
                  for f in draft.flows],
    })


def clean(draft: RunutDraft, sentences: list[Sentence]) -> CleanResult:
    valid = {s.id for s in sentences}
    dropped: list[str] = []
    draft = _repair_ids(draft, dropped)
    gaps: list[Gap] = []
    seen: set[str] = set()

    def keep(element, label: str):
        """Return the element with only real sources, or None if it must go."""
        if element.id in seen:
            dropped.append(f"{element.id}: duplicate ID, kept the first one")
            return None
        sources = _real(element.source_sentences, valid, element.id, dropped)
        if not sources:
            dropped.append(f"{element.id}: no source sentence in the SOP")
            gaps.append(Gap(
                description=f"'{label}' ({element.id}) is not backed by any SOP sentence, so Runut left it out.",
                source_sentences=[], origin="rule", rule="unsourced_element",
            ))
            return None
        seen.add(element.id)
        return element.model_copy(update={"source_sentences": sources})

    tasks = [t for t in (keep(t, t.name) for t in draft.tasks) if t]
    gateways = [g for g in (keep(g, g.question or g.id) for g in draft.gateways) if g]
    events = [e for e in (keep(e, e.name or e.id) for e in draft.events) if e]

    flows, pairs = [], set()
    for f in draft.flows:
        missing = [end for end in (f.source, f.target) if end not in seen]
        if missing:
            dropped.append(f"flow {f.source} -> {f.target}: {', '.join(missing)} does not exist")
            gaps.append(Gap(
                description=f"Flow {f.source} -> {f.target} points to {', '.join(missing)}, which is not in the model; the path after it is unclear.",
                source_sentences=[], origin="rule", rule="missing_link",
            ))
        elif (f.source, f.target) not in pairs:
            pairs.add((f.source, f.target))
            flows.append(f)

    actors = list(dict.fromkeys(draft.actors))
    for t in tasks:
        if t.actor not in actors:
            actors.append(t.actor)

    ai_gaps = [
        g.model_copy(update={"source_sentences": _real(g.source_sentences, valid, "gap", dropped)})
        for g in draft.gaps
    ]
    return CleanResult(
        draft=RunutDraft(actors=actors, tasks=tasks, gateways=gateways, events=events,
                         flows=flows, gaps=ai_gaps + gaps),
        dropped=dropped,
    )
