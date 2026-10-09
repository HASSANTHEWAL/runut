"""Command line: python -m clarity check model.bpmn"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from clarity.engine import Report, load_config, run_checks
from clarity.framework import Status
from clarity.parser import BPMNParseError, parse_bpmn

STATUS_TEXT = {
    Status.RESPECTED: "respected",
    Status.VIOLATED: "VIOLATED",
    Status.NEEDS_REVIEW: "needs review",
    Status.NOT_APPLICABLE: "n/a",
}


def format_report(report: Report, filename: str) -> str:
    lines = [f"Clarity check: {filename}", ""]
    lines.append(f"{'ID':>3}  {'Guideline':<44} {'Status':<13} Elements")
    lines.append("-" * 90)
    for r in report.results:
        name = r.name + (" (code part only)" if r.partial else "")
        elements = ", ".join(dict.fromkeys(v.element_id for v in r.violations))
        lines.append(f"{r.gid:>3}  {name:<44} {STATUS_TEXT[r.status]:<13} {elements}".rstrip())

    problems = [(r, v) for r in report.results for v in r.violations]
    if problems:
        lines += ["", "Details:"]
        for r, v in problems:
            lines.append(f"  [ID {r.gid}] {v.element_id}: {v.message}")
            lines.append(f"      measured: {v.measured}   threshold: {v.threshold}")
            lines.append(f"      fix: {v.suggestion}")

    lines += ["", report.score.summary()]
    return "\n".join(lines)


def report_to_json(report: Report, filename: str) -> str:
    data = {
        "file": filename,
        "score": asdict(report.score) | {"summary": report.score.summary()},
        "results": [asdict(r) for r in report.results],
    }
    return json.dumps(data, indent=2, ensure_ascii=False, default=str)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="clarity", description="Check BPMN understandability guidelines.")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="check a .bpmn file")
    check.add_argument("file", help="path to a .bpmn file")
    check.add_argument("--config", help="rule profile (TOML); default: config/default.toml")
    check.add_argument("--json", action="store_true", help="print the report as JSON")
    args = parser.parse_args(argv)

    try:
        model = parse_bpmn(args.file)
    except (BPMNParseError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    report = run_checks(model, load_config(args.config))
    print(report_to_json(report, args.file) if args.json else format_report(report, args.file))
    return 0
