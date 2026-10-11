"""Command line: python -m runut generate sop.pdf -o out.bpmn [--check] [--fresh]
                 python -m runut serve [--port 8000]
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from runut.gemini import WARNING as GEMINI_WARNING
from runut.llm import DEFAULT_CACHE_DIR, RunutError, settings_from_env
from runut.pipeline import run_sop


def _generate(args: argparse.Namespace) -> int:
    path = Path(args.sop)
    settings = settings_from_env()
    cache_dir = Path(os.environ.get("RUNUT_CACHE_DIR") or DEFAULT_CACHE_DIR)
    if settings.provider == "gemini":
        print(f"WARNING: {GEMINI_WARNING}\n")

    def on_step(step: str, phase: str, detail: dict) -> None:
        if step == "read" and phase == "done":
            n = detail["sentences"]
            print(f"Read {n} sentences (K1-K{n}) from {path.name}")
        if step == "ai" and phase == "done":
            print("Using the saved answer for this SOP (use --fresh to ask again)" if detail["used"] == "cache"
                  else f"New answer from {settings.provider} {settings.model}, saved in {cache_dir}/")

    result = run_sop(path.read_bytes(), filename=path.name, settings=settings, cache_dir=cache_dir,
                     fresh=args.fresh, on_step=on_step, name=args.name)
    d = result.draft
    Path(args.output).write_text(result.bpmn_xml, encoding="utf-8")
    print(f"Wrote {args.output}: {len(d.tasks)} tasks, {len(d.gateways)} gateways, "
          f"{len(d.events)} events, {len(d.flows)} flows, {len(d.actors)} lanes")

    if result.dropped:
        print(f"\nRemoved by our checks ({len(result.dropped)}):")
        for line in result.dropped:
            print(f"  - {line}")
    print(f"\n{len(d.gaps)} gap{'s' if len(d.gaps) != 1 else ''} (the SOP does not say):")
    for g in d.gaps:
        where = f" [{', '.join(g.source_sentences)}]" if g.source_sentences else ""
        found_by = "AI" if g.origin == "ai" else "aturan"
        print(f"  - [{found_by}] {g.description}{where}")

    if result.changes:
        before, after = result.report_before.score.rounded, result.report.score.rounded
        print(f"\n{len(result.changes)} safe repair{'s' if len(result.changes) != 1 else ''} "
              f"(Clarity score {before} -> {after}):")
        for c in result.changes:
            print(f"  - {c.message}")
    else:
        print("\nNo safe repair needed: the remaining findings need a person's decision.")

    if args.check:
        from clarity.cli import format_report

        print()
        print(format_report(result.report, args.output))
    return 0


def _serve(port: int) -> int:
    import uvicorn

    from runut.web import create_app

    print(f"Runut: http://127.0.0.1:{port}  (this computer only; Ctrl+C to stop)")
    # Always 127.0.0.1: the app holds an API key, so it must not be reachable from the network.
    uvicorn.run(create_app(), host="127.0.0.1", port=port, log_level="warning")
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
    srv = sub.add_parser("serve", help="start the web app on http://127.0.0.1 (this computer only)")
    srv.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    if args.command == "serve":
        return _serve(args.port)
    try:
        return _generate(args)
    except (RunutError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
