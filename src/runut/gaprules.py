"""Gap rules: deterministic checks that run after the AI and add gaps it missed.

1. check_without_decision   a check step not followed directly by a decision
2. deadline_without_late_path  a deadline in the SOP with no path for being late
3. inferred_actor           a task whose actor is not named in its source sentence

Every gap a rule adds has origin="rule", so the app can show "the AI missed
it, our rule caught it". A rule does not add a gap when the AI already
reported one for the same sentence. Word lists: config/runut.toml.
"""

from __future__ import annotations

import re
import tomllib
from functools import lru_cache
from pathlib import Path

from runut.schema import Gap, RunutDraft
from runut.sop import Sentence

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "runut.toml"


@lru_cache(maxsize=1)
def load_rules(path: Path = CONFIG_PATH) -> dict:
    with open(path, "rb") as fh:
        return tomllib.load(fh)["gap_rules"]


def _verb(name: str) -> str:
    words = re.findall(r"[^\W\d_]+", name.casefold())
    return words[0] if words else ""


def apply_gap_rules(draft: RunutDraft, sentences: list[Sentence], rules: dict | None = None) -> RunutDraft:
    rules = rules or load_rules()
    check_verbs = {w.casefold() for w in rules["check_verbs"]}
    deadlines = [re.compile(p, re.IGNORECASE) for p in rules["deadline_patterns"]]
    late_words = [w.casefold() for w in rules["late_words"]]
    text = {s.id: s.text for s in sentences}

    gateways = {g.id: g for g in draft.gateways}
    decisions = [g for g in draft.gateways if g.kind == "exclusive" and g.question.strip()]
    outgoing: dict[str, list[str]] = {}
    for f in draft.flows:
        outgoing.setdefault(f.source, []).append(f.target)

    gaps = list(draft.gaps)
    # Sentences the AI already raised a gap about: a rule does not repeat it.
    # (Two different rules on one sentence are two different problems: both stay.)
    by_ai = {sid for g in gaps if g.origin == "ai" for sid in g.source_sentences}
    added: set[tuple[str, tuple[str, ...]]] = set()

    def add(rule: str, description: str, sources: list[str]) -> None:
        key = (rule, tuple(sources))
        if any(s in by_ai for s in sources) or key in added:
            return
        gaps.append(Gap(description=description, source_sentences=sources, origin="rule", rule=rule))
        added.add(key)

    # 1. A check step needs a decision right after it.
    for t in draft.tasks:
        if _verb(t.name) not in check_verbs:
            continue
        nxt = [gateways.get(target) for target in outgoing.get(t.id, [])]
        if not any(g is not None and g.kind == "exclusive" and g.question.strip() for g in nxt):
            add("check_without_decision",
                f'Apa yang terjadi jika pemeriksaan gagal? Langkah "{t.name}" tidak diikuti keputusan.',
                list(t.source_sentences))

    # 2. A deadline needs a path for being late.
    for s in sentences:
        match = next((m for p in deadlines if (m := p.search(s.text))), None)
        if not match:
            continue
        handled = any(s.id in g.source_sentences or any(w in g.question.casefold() for w in late_words)
                      for g in decisions)
        if not handled:
            phrase = _phrase_around(s.text, match)
            add("deadline_without_late_path",
                f'Apa yang terjadi jika terlambat? {s.id} menyebut batas waktu ("{phrase}"), '
                "tetapi tidak ada jalur untuk keterlambatan.",
                [s.id])

    # 3. An actor that the source sentence does not name was inferred by the AI.
    tasks = []
    for t in draft.tasks:
        named = any(t.actor.casefold() in text.get(sid, "").casefold() for sid in t.source_sentences)
        if named or not t.actor:
            tasks.append(t)
            continue
        tasks.append(t.model_copy(update={"actor_inferred": True}))
        refs = ", ".join(t.source_sentences)
        add("inferred_actor",
            f'Aktor "{t.actor}" untuk "{t.name}" tidak disebut di {refs}: disimpulkan, perlu konfirmasi.',
            list(t.source_sentences))

    return draft.model_copy(update={"tasks": tasks, "gaps": gaps})


def _phrase_around(sentence: str, match: re.Match) -> str:
    """The deadline phrase plus the words up to the time unit, e.g. 'paling lambat 7 hari'."""
    rest = sentence[match.start():]
    unit = re.search(r"\b(hari|minggu|bulan|jam|days?|weeks?|months?|hours?)\b", rest, re.IGNORECASE)
    end = match.start() + unit.end() if unit and unit.start() < 40 else match.end()
    return sentence[match.start():end]
