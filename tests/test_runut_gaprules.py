"""Gap rules: deterministic checks after the AI that add the gaps it missed."""

from pathlib import Path

import pytest

from runut.checks import clean
from runut.gaprules import apply_gap_rules
from runut.schema import Event, Flow, Gap, Gateway, RunutDraft, Task
from runut.sop import Sentence, load_sop, split_sentences

SOP_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "sop"
ANSWERS = ["reimbursement.answer.json", "reimbursement.answer.gemini.json"]


@pytest.fixture(scope="module")
def sentences():
    return split_sentences(load_sop(SOP_DIR / "reimbursement.txt"))


def ruled(name, sentences):
    draft = clean(RunutDraft.model_validate_json((SOP_DIR / name).read_text()), sentences).draft
    return apply_gap_rules(draft, sentences)


def rule_gaps(draft, rule):
    return [g for g in draft.gaps if g.origin == "rule" and g.rule == rule]


@pytest.mark.parametrize("name", ANSWERS)
def test_sample_sop_gets_the_two_gaps_the_ai_missed_and_the_inferred_actor(sentences, name):
    d = ruled(name, sentences)
    check = rule_gaps(d, "check_without_decision")
    assert [g.source_sentences for g in check] == [["K8"]]
    assert check[0].description.startswith("Apa yang terjadi jika pemeriksaan gagal?")
    late = rule_gaps(d, "deadline_without_late_path")
    assert [g.source_sentences for g in late] == [["K2"]]
    assert late[0].description.startswith("Apa yang terjadi jika terlambat?") and "paling lambat 7 hari" in late[0].description
    actor = rule_gaps(d, "inferred_actor")
    assert [g.source_sentences for g in actor] == [["K7"]]
    assert "disimpulkan, perlu konfirmasi" in actor[0].description
    inferred = [t for t in d.tasks if t.actor_inferred]
    assert [t.source_sentences for t in inferred] == [["K7"]]


@pytest.mark.parametrize("name", ANSWERS)
def test_the_ai_gap_is_kept_and_marked_as_ai(sentences, name):
    d = ruled(name, sentences)
    ai = [g for g in d.gaps if g.origin == "ai"]
    assert [g.source_sentences for g in ai] == [["K6"]]


# ---- must not fire --------------------------------------------------------

S = [Sentence("K1", "Staf memeriksa formulir paling lambat 3 hari setelah diterima."),
     Sentence("K2", "Jika terlambat, formulir ditolak."),
     Sentence("K3", "Staf memverifikasi biaya, maksimal Rp 500.000 per malam."),
     Sentence("K4", "Manajer menyetujui formulir.")]


def model(tasks, gateways=(), flows=(), gaps=()):
    events = [Event(id="S", kind="start", name="Mulai", source_sentences=["K1"]),
              Event(id="E", kind="end", name="Selesai", source_sentences=["K4"])]
    return RunutDraft(actors=sorted({t.actor for t in tasks}), tasks=list(tasks), gateways=list(gateways),
                      events=events, flows=list(flows), gaps=list(gaps))


def test_check_followed_by_a_decision_and_a_deadline_with_a_late_path_are_fine():
    d = model(
        tasks=[Task(id="T1", name="Periksa Formulir", actor="Staf", source_sentences=["K1"]),
               Task(id="T2", name="Setujui Formulir", actor="Manajer", source_sentences=["K4"])],
        gateways=[Gateway(id="G", kind="exclusive", question="Terlambat?", source_sentences=["K1", "K2"])],
        flows=[Flow(source="S", target="T1", label="", is_default=False),
               Flow(source="T1", target="G", label="", is_default=False),
               Flow(source="G", target="T2", label="Tidak", is_default=True),
               Flow(source="G", target="E", label="Ya", is_default=False),
               Flow(source="T2", target="E", label="", is_default=False)],
    )
    out = apply_gap_rules(d, S)
    assert [g for g in out.gaps if g.origin == "rule"] == []
    assert not any(t.actor_inferred for t in out.tasks)


def test_a_join_is_not_a_decision():
    d = model(
        tasks=[Task(id="T1", name="Verifikasi Biaya", actor="Staf", source_sentences=["K3"])],
        gateways=[Gateway(id="J", kind="exclusive", question="", source_sentences=["K3"])],
        flows=[Flow(source="S", target="T1", label="", is_default=False),
               Flow(source="T1", target="J", label="", is_default=False),
               Flow(source="J", target="E", label="", is_default=False)],
    )
    assert [g.rule for g in apply_gap_rules(d, S[2:3]).gaps] == ["check_without_decision"]


def test_a_money_limit_is_not_a_deadline():
    d = model(tasks=[Task(id="T1", name="Catat Biaya", actor="Staf", source_sentences=["K3"])],
              flows=[Flow(source="S", target="T1", label="", is_default=False),
                     Flow(source="T1", target="E", label="", is_default=False)])
    assert apply_gap_rules(d, S[2:3]).gaps == []  # "maksimal Rp 500.000 per malam"


def test_a_noun_nilai_is_not_a_check_step():
    d = model(tasks=[Task(id="T1", name="Hitung Nilai Klaim", actor="Staf", source_sentences=["K3"])],
              flows=[Flow(source="S", target="T1", label="", is_default=False),
                     Flow(source="T1", target="E", label="", is_default=False)])
    assert [g for g in apply_gap_rules(d, S[2:3]).gaps if g.rule == "check_without_decision"] == []


def test_english_rules_too():
    s = [Sentence("K1", "The clerk checks the form within 5 days."), Sentence("K2", "The clerk files the form.")]
    d = RunutDraft(
        actors=["Clerk"],
        tasks=[Task(id="T1", name="Check Form", actor="Clerk", source_sentences=["K1"]),
               Task(id="T2", name="File Form", actor="Clerk", source_sentences=["K2"])],
        gateways=[], events=[Event(id="S", kind="start", name="Start", source_sentences=["K1"]),
                             Event(id="E", kind="end", name="End", source_sentences=["K2"])],
        flows=[Flow(source="S", target="T1", label="", is_default=False),
               Flow(source="T1", target="T2", label="", is_default=False),
               Flow(source="T2", target="E", label="", is_default=False)],
        gaps=[],
    )
    assert sorted(g.rule for g in apply_gap_rules(d, s).gaps) == ["check_without_decision", "deadline_without_late_path"]


def test_a_rule_does_not_repeat_a_gap_the_ai_already_found():
    d = model(tasks=[Task(id="T1", name="Verifikasi Biaya", actor="Staf", source_sentences=["K3"])],
              flows=[Flow(source="S", target="T1", label="", is_default=False),
                     Flow(source="T1", target="E", label="", is_default=False)],
              gaps=[Gap(description="Tidak jelas jika biaya ditolak.", source_sentences=["K3"])])
    out = apply_gap_rules(d, S[2:3])
    assert [(g.origin, g.rule) for g in out.gaps] == [("ai", None)]


def test_rules_do_not_change_the_ai_schema():
    # The origin/rule/actor_inferred fields are ours: the AI never sees them,
    # so every cached answer keeps its key.
    text = str(RunutDraft.model_json_schema())
    assert "origin" not in text and "actor_inferred" not in text and "'rule'" not in text
