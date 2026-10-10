"""Command line: python -m runut generate sop.pdf -o out.bpmn [--check] [--fresh]"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv

from runut.bpmn import to_bpmn
from runut.checks import clean
from runut.gemini import WARNING as GEMINI_WARNING
from runut.llm import DEFAULT_CACHE_DIR, RunutError, generate_draft, settings_from_env
from runut.sop import Sentence, load_sop, split_sentences


def _process_name(sentences: list[Sentence], path: Path) -> str:
    """The SOP's title when its first line is one (short, no full stop); else the file name."""
    first = sentences[0].text
    if not re.search(r"[.!?:]$", first) and len(first.split()) <= 10:
        return first
    return path.stem.replace("_", " ").replace("-", " ")


def _generate(args: argparse.Namespace) -> int:
    path = Path(args.sop)
    sentences = split_sentences(load_sop(path))
    if not sentences:
        raise RunutError(f"No text found in {path.name}.")
    settings = settings_from_env()
    cache_dir = Path(os.environ.get("RUNUT_CACHE_DIR") or DEFAULT_CACHE_DIR)
    if settings.provider == "gemini":
        print(f"WARNING: {GEMINI_WARNING}\n")
    print(f"Read {len(sentences)} sentences (K1-K{len(sentences)}) from {path.name}")

    draft, cached = generate_draft(sentences, settings=settings, cache_dir=cache_dir, fresh=args.fresh)
    print("Using the saved answer for this SOP (use --fresh to ask again)" if cached
          else f"New answer from {settings.provider} {settings.model}, saved in {cache_dir}/")

    result = clean(draft, sentences)
    d = result.draft
    Path(args.output).write_text(to_bpmn(d, sentences, process_name=args.name or _process_name(sentences, path)),
                                 encoding="utf-8")
    print(f"Wrote {args.output}: {len(d.tasks)} tasks, {len(d.gateways)} gateways, "
          f"{len(d.events)} events, {len(d.flows)} flows, {len(d.actors)} lanes")

    if result.dropped:
        print(f"\nRemoved by our checks ({len(result.dropped)}):")
        for line in result.dropped:
            print(f"  - {line}")
    print(f"\n{len(d.gaps)} gap{'s' if len(d.gaps) != 1 else ''} (the SOP does not say):")
    for g in d.gaps:
        where = f" [{', '.join(g.source_sentences)}]" if g.source_sentences else ""
        print(f"  - {g.description}{where}")

    if args.check:
        from clarity.cli import format_report
        from clarity.engine import load_config, run_checks
        from clarity.parser import parse_bpmn

        print()
        print(format_report(run_checks(parse_bpmn(args.output), load_config()), args.output))
    return 0


def main(argv: list[str] | None = None) -> int:
    load_dotenv()  # reads .env into the environment; existing variables win
    parser = argparse.ArgumentParser(prog="runut", description="Turn an SOP into BPMN with source links.")
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate", help="read an SOP (.txt, .pdf, .docx) and write BPMN")
    gen.add_argument("sop", help="path to the SOP file")
    gen.add_argument("-o", "--output", required=True, help="where to write the .bpmn file")
    gen.add_argument("--check", action="store_true", help="run Clarity on the result")
    gen.add_argument("--fresh", action="store_true", help="ask the AI again instead of using the saved answer")
    gen.add_argument("--name", help="process name (default: the SOP's title)")
    args = parser.parse_args(argv)
    try:
        return _generate(args)
    except (RunutError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
