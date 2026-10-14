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


# ---- deadline rule: the decision about time must belong to THAT deadline ----

PENGADAAN = split_sentences(load_sop(SOP_DIR / "pengadaan-barang.txt"))


def pengadaan(*, after_send="G_Terlambat", late_cites=("K16",), budget_cites=("K6", "K7", "K8", "K9")):
    """K6/K7: Kepala Unit assesses within 3 working days; K15/K16: supplier delivers
    within 14 working days, and a late delivery gets a warning letter."""
    return RunutDraft(
        actors=["Kepala Unit", "Pemasok", "Bagian Pengadaan"],
        tasks=[Task(id="T_Nilai", name="Menilai Permintaan", actor="Kepala Unit", source_sentences=["K6", "K7"]),
               Task(id="T_Kirim", name="Mengirim Barang", actor="Pemasok", source_sentences=["K15"]),
               Task(id="T_Tegur", name="Mengirim Surat Teguran", actor="Bagian Pengadaan", source_sentences=["K16"]),
               Task(id="T_Arsip", name="Mengarsipkan Dokumen", actor="Bagian Pengadaan", source_sentences=["K20"])],
        gateways=[Gateway(id="G_Anggaran", kind="exclusive", question="Sesuai anggaran?",
                          source_sentences=list(budget_cites)),
                  Gateway(id="G_Terlambat", kind="exclusive", question="Apakah barang terlambat?",
                          source_sentences=list(late_cites))],
        events=[Event(id="S", kind="start", name="Permintaan dibuat", source_sentences=["K5"]),
                Event(id="E_Tolak", kind="end", name="Permintaan ditolak", source_sentences=["K8"]),
                Event(id="E", kind="end", name="Dokumen diarsipkan", source_sentences=["K20"])],
        flows=[Flow(source="S", target="T_Nilai", label="", is_default=False),
               Flow(source="T_Nilai", target="G_Anggaran", label="", is_default=False),
               Flow(source="G_Anggaran", target="E_Tolak", label="Tidak", is_default=False),
               Flow(source="G_Anggaran", target="T_Kirim", label="Ya", is_default=True),
               Flow(source="T_Kirim", target=after_send, label="", is_default=False),
               Flow(source="G_Terlambat", target="T_Tegur", label="Ya", is_default=False),
               Flow(source="G_Terlambat", target="T_Arsip", label="Tidak", is_default=True),
               Flow(source="T_Tegur", target="T_Arsip", label="", is_default=False),
               Flow(source="T_Arsip", target="E", label="", is_default=False)],
        gaps=[],
    )


def late_sources(draft):
    return [g.source_sentences for g in draft.gaps if g.rule == "deadline_without_late_path"]


def test_a_late_decision_about_k15_does_not_cover_the_k7_deadline():
    # Real run: "Apakah barang terlambat?" (about the delivery) used to mark every
    # deadline as handled, and G_Anggaran citing K7 but asking about the budget did too.
    assert late_sources(apply_gap_rules(pengadaan(), PENGADAAN)) == [["K7"]]


def test_a_late_decision_right_after_the_task_covers_its_deadline():
    # "Apakah barang terlambat?" comes right after T_Kirim, which cites K15: handled.
    assert ["K15"] not in late_sources(apply_gap_rules(pengadaan(), PENGADAAN))


def test_a_late_decision_that_cites_the_deadline_covers_it_wherever_it_is():
    d = pengadaan(late_cites=("K15", "K16"))
    d = d.model_copy(update={"flows": [f.model_copy(update={"target": "T_Arsip"}) if f.source == "T_Kirim" else f
                                       for f in d.flows]})
    assert late_sources(apply_gap_rules(d, PENGADAAN)) == [["K7"]]


def test_a_late_decision_elsewhere_does_not_cover_k15():
    # The time decision neither cites K15 nor follows the task that cites it.
    d = pengadaan(after_send="T_Arsip")
    assert late_sources(apply_gap_rules(d, PENGADAAN)) == [["K7"], ["K15"]]


def test_time_words_match_whole_words_only():
    s = [Sentence("K1", "The clerk files the form within 5 days."), Sentence("K2", "The clerk checks the template.")]
    d = RunutDraft(
        actors=["Clerk"],
        tasks=[Task(id="T1", name="File Form", actor="Clerk", source_sentences=["K1"])],
        gateways=[Gateway(id="G", kind="exclusive", question="Template related?", source_sentences=["K1", "K2"])],
        events=[Event(id="S", kind="start", name="Start", source_sentences=["K1"]),
                Event(id="E", kind="end", name="End", source_sentences=["K2"])],
        flows=[Flow(source="S", target="T1", label="", is_default=False),
               Flow(source="T1", target="G", label="", is_default=False),
               Flow(source="G", target="E", label="Yes", is_default=True)],
        gaps=[],
    )
    # "Template related?" contains "late" inside other words: not a decision about time.
    assert late_sources(apply_gap_rules(d, s)) == [["K1"]]


def test_the_real_pengadaan_run_now_keeps_the_k7_gap():
    # The real claude-code (sonnet) answer where the bug was seen: its only time
    # decision, "Apakah barang terlambat?", belongs to K15/K16, so K7 must stay a gap.
    draft = RunutDraft.model_validate_json((SOP_DIR / "pengadaan-barang.answer.claude-code.json").read_text())
    d = apply_gap_rules(clean(draft, PENGADAAN).draft, PENGADAAN)
    assert late_sources(d) == [["K7"]]
