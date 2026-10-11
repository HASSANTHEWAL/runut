"""Repair loop: safe structural fixes on Runut's draft, with a change log.

"Safe" means the fix changes only how the process is drawn, never what the
SOP says happens. Anything that would need information the SOP does not
give becomes a gap instead (origin "rule").

    pass_through_gateway  remove a gateway with one way in and one way out (ID 20)
    implicit_merge        an element with several ways in gets an XOR join (ID 16)
    implicit_split        an element with several labelled ways out gets an XOR split (ID 16)
    dead_end              a path that just stops gets an end event, and a gap (ID 12)
    question_mark         a decision's question gets its "?" (ID 34)
    default_flow          the branch labelled "selain itu"/"otherwise" becomes the default (ID 22)
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from functools import lru_cache

from runut.gaprules import CONFIG_PATH
from runut.schema import Event, Flow, Gap, Gateway, RunutDraft


@lru_cache(maxsize=1)
def _otherwise() -> tuple[str, ...]:
    with open(CONFIG_PATH, "rb") as fh:
        return tuple(w.casefold() for w in tomllib.load(fh)["repair"]["otherwise_labels"])


@dataclass(frozen=True)
class Change:
    fix: str          # which fix, e.g. "question_mark"
    element_id: str   # the element it changed or added
    pesan: str        # what changed, in Bahasa Indonesia
    message: str      # the same in English


@dataclass(frozen=True)
class RepairResult:
    draft: RunutDraft
    changes: list[Change] = field(default_factory=list)
    added: set[str] = field(default_factory=set)  # ids of elements the repair added


def repair(draft: RunutDraft) -> RepairResult:
    tasks, events = list(draft.tasks), list(draft.events)
    gateways, flows, gaps = list(draft.gateways), list(draft.flows), list(draft.gaps)
    changes: list[Change] = []
    added: set[str] = set()
    taken = {x.id for x in (*tasks, *gateways, *events)}

    def fresh(base: str) -> str:
        new, i = base, 1
        while new in taken:
            i += 1
            new = f"{base}_{i}"
        taken.add(new)
        return new

    def label_of(node_id: str) -> str:
        for t in tasks:
            if t.id == node_id:
                return t.name
        for g in gateways:
            if g.id == node_id:
                return g.question or node_id
        for e in events:
            if e.id == node_id:
                return e.name or node_id
        return node_id

    def sources_of(node_id: str) -> list[str]:
        for x in (*tasks, *gateways, *events):
            if x.id == node_id:
                return list(x.source_sentences)
        return []

    def ins(node_id):
        return [f for f in flows if f.target == node_id]

    def outs(node_id):
        return [f for f in flows if f.source == node_id]

    # 1. A gateway with one way in and one way out decides nothing: remove it.
    for g in list(gateways):
        i, o = ins(g.id), outs(g.id)
        if len(i) == 1 and len(o) == 1:
            flows.remove(i[0])
            flows.remove(o[0])
            flows.append(Flow(source=i[0].source, target=o[0].target, label=o[0].label or i[0].label,
                              is_default=i[0].is_default))
            gateways.remove(g)
            changes.append(Change("pass_through_gateway", g.id,
                                  f'Gateway "{label_of(g.id)}" dihapus: hanya satu jalur masuk dan satu keluar.',
                                  f'Removed gateway "{label_of(g.id)}": one way in and one way out.'))

    # 2. Several ways into a task or event: make the merge an explicit XOR join.
    for node in [*tasks, *events]:
        incoming = ins(node.id)
        if len(incoming) < 2:
            continue
        join = Gateway(id=fresh(f"G_Gabung_{node.id}"), kind="exclusive", question="",
                       source_sentences=list(node.source_sentences))
        gateways.append(join)
        added.add(join.id)
        for f in incoming:
            flows[flows.index(f)] = f.model_copy(update={"target": join.id})
        flows.append(Flow(source=join.id, target=node.id, label="", is_default=False))
        changes.append(Change("implicit_merge", join.id,
                              f'Gateway penggabung ditambahkan sebelum "{label_of(node.id)}" ({len(incoming)} jalur masuk).',
                              f'Added a merging gateway before "{label_of(node.id)}" ({len(incoming)} ways in).'))

    # 3. Several ways out of a task or event: an XOR split only if every way has a
    #    condition label; otherwise we cannot tell a choice from parallel work.
    for node in [*tasks, *events]:
        outgoing = outs(node.id)
        if len(outgoing) < 2:
            continue
        name = label_of(node.id)
        if not all(f.label.strip() for f in outgoing):
            gaps.append(Gap(description=f'Langkah "{name}" bercabang ke {len(outgoing)} arah tanpa syarat: '
                                        "dikerjakan bersamaan atau dipilih salah satu? SOP tidak jelas.",
                            source_sentences=list(node.source_sentences), origin="rule", rule="unclear_split"))
            continue
        split = Gateway(id=fresh(f"G_Cabang_{node.id}"), kind="exclusive", question="",
                        source_sentences=list(node.source_sentences))
        gateways.append(split)
        added.add(split.id)
        for f in outgoing:
            flows[flows.index(f)] = f.model_copy(update={"source": split.id})
        flows.append(Flow(source=node.id, target=split.id, label="", is_default=False))
        gaps.append(Gap(description=f'Percabangan setelah "{name}" ({", ".join(f.label for f in outgoing)}) '
                                    "belum punya pertanyaan di SOP. Tuliskan pertanyaan yang diputuskan.",
                        source_sentences=list(node.source_sentences), origin="rule", rule="split_without_question"))
        changes.append(Change("implicit_split", split.id,
                              f'Gateway percabangan ditambahkan setelah "{name}" ({len(outgoing)} jalur bersyarat).',
                              f'Added a splitting gateway after "{name}" ({len(outgoing)} labelled ways out).'))

    # 4. A path that just stops gets an end event, and the open question becomes a gap.
    for node_id in [x.id for x in (*tasks, *gateways, *events)]:
        is_end = any(e.id == node_id and e.kind == "end" for e in events)
        if is_end or outs(node_id):
            continue
        name = label_of(node_id)
        end = Event(id=fresh(f"E_Akhir_{node_id}"), kind="end", name=f"{name} selesai",
                    source_sentences=sources_of(node_id))
        events.append(end)
        added.add(end.id)
        flows.append(Flow(source=node_id, target=end.id, label="", is_default=False))
        gaps.append(Gap(description=f'Jalur berhenti setelah "{name}": SOP tidak menyebut apa yang terjadi selanjutnya.',
                        source_sentences=sources_of(node_id), origin="rule", rule="dead_end"))
        changes.append(Change("dead_end", end.id,
                              f'End event ditambahkan setelah "{name}": jalurnya berhenti tanpa akhir.',
                              f'Added an end event after "{name}": the path stopped without an end.'))

    # 5. A decision asks a question: add the missing "?".
    for i, g in enumerate(gateways):
        if g.kind == "exclusive" and len(outs(g.id)) > 1 and g.question.strip() and not g.question.rstrip().endswith("?"):
            question = g.question.rstrip(" .") + "?"
            gateways[i] = g.model_copy(update={"question": question})
            changes.append(Change("question_mark", g.id,
                                  f'Tanda tanya ditambahkan: "{question}".',
                                  f'Added the question mark: "{question}".'))

    # 6. The default flow, only when exactly one branch is literally "otherwise".
    for g in gateways:
        outgoing = outs(g.id)
        if g.kind != "exclusive" or len(outgoing) < 2 or any(f.is_default for f in outgoing):
            continue
        named = [f for f in outgoing if f.label.strip().casefold() in _otherwise()]
        if len(named) == 1:
            flows[flows.index(named[0])] = named[0].model_copy(update={"is_default": True})
            changes.append(Change("default_flow", g.id,
                                  f'Cabang "{named[0].label}" dijadikan default flow untuk "{label_of(g.id)}".',
                                  f'Made the "{named[0].label}" branch the default flow of "{label_of(g.id)}".'))

    if not changes and len(gaps) == len(draft.gaps):
        return RepairResult(draft=draft)
    return RepairResult(
        draft=draft.model_copy(update={"tasks": tasks, "gateways": gateways, "events": events,
                                       "flows": flows, "gaps": gaps}),
        changes=changes, added=added,
    )
