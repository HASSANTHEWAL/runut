import json
from itertools import combinations
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from clarity.engine import load_config, run_checks
from clarity.framework import Status
from clarity.parser import parse_bpmn
from runut.bpmn import RUNUT_NS, to_bpmn
from runut.checks import clean
from runut.schema import RunutDraft
from runut.sop import load_sop, split_sentences

SOP_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "sop"


@pytest.fixture(scope="module")
def sentences():
    return split_sentences(load_sop(SOP_DIR / "reimbursement.txt"))


@pytest.fixture(scope="module")
def draft(sentences):
    raw = RunutDraft.model_validate_json((SOP_DIR / "reimbursement.answer.json").read_text())
    return clean(raw, sentences).draft


@pytest.fixture(scope="module")
def xml(draft, sentences):
    return to_bpmn(draft, sentences, process_name="Penggantian Biaya Perjalanan Dinas")


@pytest.fixture(scope="module")
def model(xml):
    return parse_bpmn(xml.encode())


def test_clarity_can_read_every_element(model, draft):
    assert len(model.elements) == len(draft.tasks) + len(draft.gateways) + len(draft.events)
    assert len(model.flows) == len(draft.flows)


def test_documentation_is_the_source_sentence_text(model, sentences):
    k2 = sentences[1].text
    assert model.element_by_id["T_Isi"].documentation == f"K2: {k2}"
    gw = model.element_by_id["G_Lengkap"].documentation
    assert gw.startswith("K5: Jika dokumen belum lengkap") and " K6: Jika dokumen sudah lengkap" in gw


def test_sentence_ids_are_in_an_extension_element(xml):
    root = ET.fromstring(xml)
    task = next(e for e in root.iter() if e.get("id") == "T_Isi")
    refs = [s.get("ref") for s in task.iter(f"{{{RUNUT_NS}}}source")]
    assert refs == ["K2"]


def test_gaps_are_stored_in_the_process(xml):
    root = ET.fromstring(xml)
    gaps = list(root.iter(f"{{{RUNUT_NS}}}gap"))
    assert len(gaps) == 1
    assert gaps[0].get("sources") == "K6" and gaps[0].get("origin") == "ai"
    assert "tidak disetujui" in gaps[0].text


def test_rule_gaps_and_inferred_actors_are_stored_too(sentences, draft):
    from runut.gaprules import apply_gap_rules

    root = ET.fromstring(to_bpmn(apply_gap_rules(draft, sentences), sentences))
    origins = [(g.get("origin"), g.get("rule")) for g in root.iter(f"{{{RUNUT_NS}}}gap")]
    assert ("rule", "deadline_without_late_path") in origins
    task = next(e for e in root.iter() if e.get("id") == "T_Terus")
    actor = next(task.iter(f"{{{RUNUT_NS}}}actor"))
    assert actor.get("name") == "Atasan Langsung" and actor.get("inferred") == "true"


def test_one_lane_per_actor_and_gateways_follow_their_neighbours(model):
    lanes = {lane.name: lane.id for lane in model.lanes}
    assert set(lanes) == {"Karyawan", "Atasan Langsung", "Bagian Keuangan"}
    e = model.element_by_id
    assert e["T_Verif"].lane_id == lanes["Bagian Keuangan"]
    assert e["G_Lengkap"].lane_id == lanes["Atasan Langsung"]
    assert e["E_Mulai"].lane_id == lanes["Karyawan"]


def test_default_flows_are_set(model):
    default = next(f for f in model.flows if f.source == "G_Lengkap" and f.is_default)
    assert default.target == "T_Kembali" and default.name == "Tidak"


def test_every_element_and_flow_is_drawn_without_overlap(model, xml):
    assert model.has_di
    drawn = {s.element_id for s in model.shapes}
    assert {e.id for e in model.elements} <= drawn
    edges = {e.get("bpmnElement") for e in ET.fromstring(xml).iter() if e.tag.endswith("BPMNEdge")}
    assert {f.id for f in model.flows} <= edges
    boxes = [model.shape_by_id[e.id].bounds for e in model.elements]
    for a, b in combinations(boxes, 2):
        apart = (a.x + a.width <= b.x or b.x + b.width <= a.x
                 or a.y + a.height <= b.y or b.y + b.height <= a.y)
        assert apart, (a, b)


def test_clarity_finds_the_basics_respected(model):
    results = {r.gid: r.status for r in run_checks(model, load_config()).results}
    # 8: real descriptions; 12: start and end events; 17: XOR markers shown;
    # 22: default flows; 34: questions and labelled branches.
    for gid in (8, 12, 17, 22, 34):
        assert results[gid] is Status.RESPECTED, gid


def test_labels_are_escaped(sentences, draft):
    tricky = draft.model_copy(update={"tasks": [
        draft.tasks[0].model_copy(update={"name": 'Cek <data> & "biaya"'}), *draft.tasks[1:]]})
    model = parse_bpmn(to_bpmn(tricky, sentences).encode())
    assert model.element_by_id["T_Isi"].name == 'Cek <data> & "biaya"'


def test_same_draft_gives_the_same_xml(draft, sentences, xml):
    assert to_bpmn(draft, sentences, process_name="Penggantian Biaya Perjalanan Dinas") == xml
