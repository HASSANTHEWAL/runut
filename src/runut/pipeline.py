"""SOP -> BPMN in four steps, shared by the command line and the web app.

    read   membaca kalimat   SOP bytes -> numbered sentences K1, K2, ...
    ai     menunggu AI       the AI's answer (saved example, cache, or a new call)
    check  memeriksa         our checks: real sources, real flows, gap rules
    draw   menggambar        BPMN XML with layout, then Clarity on it
    repair memperbaiki       safe structural fixes, redraw, Clarity again

on_step(step, "start" | "done", detail) reports progress, so a 1-2 minute
AI call is never a silent wait.
"""

from __future__ import annotations

import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from clarity.engine import Report, load_config, run_checks
from clarity.parser import parse_bpmn
from runut.answers import UserAnswer, answer_sentence, close_answered
from runut.bpmn import to_bpmn
from runut.checks import clean
from runut.gaprules import apply_gap_rules
from runut.repair import Change, repair
from runut.llm import RunutError, Settings, generate_draft
from runut.schema import RunutDraft
from runut.sop import Sentence, load_sop, split_sentences

STEPS = ("read", "ai", "check", "draw", "repair")
StepCallback = Callable[[str, str, dict], None]


@dataclass(frozen=True)
class PipelineResult:
    sentences: list[Sentence]
    draft: RunutDraft        # after our checks
    dropped: list[str]       # what our checks removed
    bpmn_xml: str
    report: Report           # Clarity on the final BPMN (after repair)
    process_name: str
    used: str                # "example" | "cache" | "ai"
    report_before: Report | None = None  # Clarity before the repair loop
    changes: tuple[Change, ...] = ()     # the repair loop's change log
    added: frozenset[str] = frozenset()  # element ids the repair added
    answers: tuple[UserAnswer, ...] = ()  # the user's answers (J1, J2, ...) the model was built with


def process_name(sentences: list[Sentence], filename: str) -> str:
    """The SOP's title when its first line is one (short, no full stop); else the file name."""
    first = sentences[0].text
    if not re.search(r"[.!?:]$", first) and len(first.split()) <= 10:
        return first
    return Path(filename).stem.replace("_", " ").replace("-", " ")


def _read(data: bytes, filename: str) -> list[Sentence]:
    suffix = Path(filename).suffix.lower()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"sop{suffix}"  # never the uploaded name: it is untrusted
        path.write_bytes(data)
        return split_sentences(load_sop(path))


def run_sop(
    data: bytes,
    *,
    filename: str,
    settings: Settings,
    cache_dir: Path,
    fresh: bool = False,
    draft: RunutDraft | None = None,
    client=None,
    on_step: StepCallback | None = None,
    name: str | None = None,
) -> PipelineResult:
    """Read the SOP file, then run all steps. Pass `draft` to use a saved answer instead of the AI."""
    sentences = _read(data, filename)
    if not sentences:
        raise RunutError(f"No text found in {filename}.")
    return run_model(sentences, filename=filename, settings=settings, cache_dir=cache_dir, fresh=fresh,
                     draft=draft, client=client, on_step=on_step, name=name)


def run_model(
    sop_sentences: list[Sentence],
    *,
    filename: str,
    settings: Settings,
    cache_dir: Path,
    fresh: bool = False,
    draft: RunutDraft | None = None,
    client=None,
    on_step: StepCallback | None = None,
    name: str | None = None,
    answers: list[UserAnswer] | tuple[UserAnswer, ...] = (),
) -> PipelineResult:
    """All steps from the SOP sentences plus the user's answers (J1, J2, ...)."""
    report = on_step or (lambda step, phase, detail: None)

    report("read", "start", {})
    sentences = [*sop_sentences, *(answer_sentence(a) for a in answers)]
    report("read", "done", {"sentences": len(sop_sentences), "answers": len(answers)})

    report("ai", "start", {"provider": settings.provider, "model": settings.model})
    if draft is not None:
        used = "example"
    else:
        draft, cached = generate_draft(sentences, settings=settings, cache_dir=cache_dir, fresh=fresh, client=client)
        used = "cache" if cached else "ai"
    report("ai", "done", {"used": used})

    report("check", "start", {})
    cleaned = clean(draft, sentences)
    checked = apply_gap_rules(cleaned.draft, sentences)  # gaps the AI missed
    checked = close_answered(checked, answers)           # gaps the user answered
    gaps = checked.gaps
    report("check", "done", {"dropped": len(cleaned.dropped), "gaps": len(gaps),
                             "gaps_ai": sum(g.origin == "ai" for g in gaps),
                             "gaps_rule": sum(g.origin == "rule" for g in gaps)})

    report("draw", "start", {})
    title = name or process_name(sop_sentences, filename)
    config = load_config()
    xml = to_bpmn(checked, sentences, process_name=title)
    before = run_checks(parse_bpmn(xml.encode()), config)
    report("draw", "done", {"lanes": len(checked.actors), "tasks": len(checked.tasks), "score": before.score.rounded})

    report("repair", "start", {})
    fixed = repair(checked)
    final, after, changes, added = checked, before, (), frozenset()
    if fixed.draft is not checked:
        fixed_draft = close_answered(fixed.draft, answers)
        fixed_xml = to_bpmn(fixed_draft, sentences, process_name=title)
        fixed_report = run_checks(parse_bpmn(fixed_xml.encode()), config)
        # Safety net: a repair must never make the model score worse.
        if (fixed_report.score.value or 0) >= (before.score.value or 0):
            final, xml, after = fixed_draft, fixed_xml, fixed_report
            changes, added = tuple(fixed.changes), frozenset(fixed.added)
    report("repair", "done", {"changes": len(changes), "before": before.score.rounded, "after": after.score.rounded})

    return PipelineResult(sentences=sentences, draft=final, dropped=cleaned.dropped, bpmn_xml=xml,
                          report=after, process_name=title, used=used,
                          report_before=before, changes=changes, added=added, answers=tuple(answers))
