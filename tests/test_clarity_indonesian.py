"""Every Clarity finding can be shown in Bahasa Indonesia (the web app's first language)."""

from pathlib import Path

import pytest

from clarity.checks import ALL_GUIDELINES
from clarity.engine import load_config, run_checks
from clarity.parser import parse_bpmn

ROOT = Path(__file__).resolve().parents[1]
BPMN_FILES = sorted((ROOT / "fixtures" / "checks").glob("*.bpmn")) + sorted((ROOT / "fixtures" / "golden").glob("*.bpmn"))


def test_every_guideline_has_an_indonesian_name():
    missing = [g.gid for g in ALL_GUIDELINES if not g.nama]
    assert missing == []


@pytest.mark.parametrize("path", BPMN_FILES, ids=lambda p: p.name)
def test_every_violation_has_indonesian_text(path):
    for r in run_checks(parse_bpmn(path), load_config()).results:
        for v in r.violations:
            assert v.pesan and v.saran, f"ID {r.gid} on {v.element_id}: {v.message}"
            assert v.pesan != v.message


def test_runut_output_too():
    from runut.llm import Settings
    from runut.pipeline import run_sop
    from runut.schema import RunutDraft

    sop = ROOT / "fixtures" / "sop" / "reimbursement.txt"
    for name in ("reimbursement.answer.json", "reimbursement.answer.gemini.json"):
        draft = RunutDraft.model_validate_json((sop.parent / name).read_text())
        r = run_sop(sop.read_bytes(), filename=sop.name, settings=Settings("gemini", "x", "high"),
                    cache_dir=ROOT / ".no-cache", draft=draft)
        for res in r.report.results:
            assert all(v.pesan and v.saran for v in res.violations), res.gid
