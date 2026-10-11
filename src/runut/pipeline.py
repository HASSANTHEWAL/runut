"""SOP -> BPMN in four steps, shared by the command line and the web app.

    read   membaca kalimat   SOP bytes -> numbered sentences K1, K2, ...
    ai     menunggu AI       the AI's answer (saved example, cache, or a new call)
    check  memeriksa         our checks: real sources, real flows, gaps
    draw   menggambar        BPMN XML with layout, then Clarity on it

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
from runut.bpmn import to_bpmn
from runut.checks import clean
from runut.gaprules import apply_gap_rules
from runut.llm import RunutError, Settings, generate_draft
from runut.schema import RunutDraft
from runut.sop import Sentence, load_sop, split_sentences

STEPS = ("read", "ai", "check", "draw")
StepCallback = Callable[[str, str, dict], None]


@dataclass(frozen=True)
class PipelineResult:
    sentences: list[Sentence]
    draft: RunutDraft        # after our checks
    dropped: list[str]       # what our checks removed
    bpmn_xml: str
    report: Report           # Clarity on the generated BPMN
    process_name: str
    used: str                # "example" | "cache" | "ai"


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
    """Run all four steps. Pass `draft` to use a saved answer instead of the AI."""
    report = on_step or (lambda step, phase, detail: None)

    report("read", "start", {})
    sentences = _read(data, filename)
    if not sentences:
        raise RunutError(f"No text found in {filename}.")
    report("read", "done", {"sentences": len(sentences)})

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
    gaps = checked.gaps
    report("check", "done", {"dropped": len(cleaned.dropped), "gaps": len(gaps),
                             "gaps_ai": sum(g.origin == "ai" for g in gaps),
                             "gaps_rule": sum(g.origin == "rule" for g in gaps)})

    report("draw", "start", {})
    title = name or process_name(sentences, filename)
    xml = to_bpmn(checked, sentences, process_name=title)
    clarity = run_checks(parse_bpmn(xml.encode()), load_config())
    d = checked
    report("draw", "done", {"lanes": len(d.actors), "tasks": len(d.tasks), "score": clarity.score.rounded})

    return PipelineResult(sentences=sentences, draft=d, dropped=cleaned.dropped, bpmn_xml=xml,
                          report=clarity, process_name=title, used=used)
