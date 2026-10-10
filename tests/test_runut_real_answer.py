"""A real AI answer (Gemini, first live run) next to the hand-written one.

reimbursement.answer.json        hand-written example (marks "Tidak" as default)
reimbursement.answer.gemini.json real gemini-3.6-flash answer (marks "Ya" as default)
"""

from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from clarity.engine import load_config, run_checks
from clarity.framework import Status
from clarity.parser import parse_bpmn
from runut.bpmn import to_bpmn
from runut.checks import clean
from runut.schema import RunutDraft
from runut.sop import load_sop, split_sentences

SOP_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "sop"
ANSWERS = ["reimbursement.answer.json", "reimbursement.answer.gemini.json"]


@pytest.fixture(scope="module")
def sentences():
    return split_sentences(load_sop(SOP_DIR / "reimbursement.txt"))


def build(name, sentences):
    result = clean(RunutDraft.model_validate_json((SOP_DIR / name).read_text()), sentences)
    return result, to_bpmn(result.draft, sentences)


def test_real_answer_passes_our_checks_untouched(sentences):
    result, _ = build("reimbursement.answer.gemini.json", sentences)
    assert result.dropped == []
    d = result.draft
    assert all(x.source_sentences for x in [*d.tasks, *d.gateways, *d.events])
    # The deliberate gap: the SOP never says what happens to a rejected claim.
    assert any("K6" in g.source_sentences for g in d.gaps)


def test_real_answer_gives_a_model_clarity_likes(sentences):
    _, xml = build("reimbursement.answer.gemini.json", sentences)
    results = {r.gid: r.status for r in run_checks(parse_bpmn(xml.encode()), load_config()).results}
    for gid in (8, 12, 17, 22, 34):
        assert results[gid] is Status.RESPECTED, gid


def _boxes_and_edges(xml):
    root = ET.fromstring(xml)
    model = parse_bpmn(xml.encode())
    nodes = {e.id for e in model.elements}
    boxes = {s.element_id: s.bounds for s in model.shapes if s.element_id in nodes}
    flows = {f.id: f for f in model.flows}
    edges = []
    for edge in root.iter():
        if edge.tag.endswith("BPMNEdge"):
            pts = [(float(w.get("x")), float(w.get("y"))) for w in edge if w.tag.endswith("waypoint")]
            edges.append((flows[edge.get("bpmnElement")], pts))
    return boxes, edges


def _crosses(p, q, b, margin=2):
    """Does the axis-aligned segment p-q run through the inside of box b?"""
    left, right = b.x + margin, b.x + b.width - margin
    top, bottom = b.y + margin, b.y + b.height - margin
    (x1, y1), (x2, y2) = p, q
    if x1 == x2:
        return left < x1 < right and min(y1, y2) < bottom and max(y1, y2) > top
    if y1 == y2:
        return top < y1 < bottom and min(x1, x2) < right and max(x1, x2) > left
    return False


@pytest.mark.parametrize("name", ANSWERS)
def test_no_arrow_runs_through_another_box(sentences, name):
    _, xml = build(name, sentences)
    boxes, edges = _boxes_and_edges(xml)
    for flow, pts in edges:
        for p, q in zip(pts, pts[1:]):
            for element_id, b in boxes.items():
                if element_id in (flow.source, flow.target):
                    continue
                assert not _crosses(p, q, b), f"{flow.source}->{flow.target} crosses {element_id}"


@pytest.mark.parametrize("name", ANSWERS)
def test_main_path_stays_on_top_whichever_branch_is_default(sentences, name):
    _, xml = build(name, sentences)
    boxes, _ = _boxes_and_edges(xml)
    main, loop_back = ("T_Nilai", "T_Kembali") if name == ANSWERS[0] else ("T_MenilaiKlaim", "T_KembalikanFormulir")
    assert boxes[main].y < boxes[loop_back].y
