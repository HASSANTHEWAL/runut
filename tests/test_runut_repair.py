"""Repair loop: safe structural fixes only, with a change log and score before -> after."""

from pathlib import Path

import pytest

from clarity.engine import load_config, run_checks
from clarity.parser import parse_bpmn
from runut.bpmn import to_bpmn
from runut.checks import clean
from runut.repair import repair
from runut.schema import Flow, Gateway, RunutDraft
from runut.sop import load_sop, split_sentences

SOP_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "sop"


@pytest.fixture(scope="module")
def sentences():
    return split_sentences(load_sop(SOP_DIR / "reimbursement.txt"))


@pytest.fixture
def base(sentences) -> RunutDraft:
    """The hand-written answer: clean, so repair must leave it alone."""
    return clean(RunutDraft.model_validate_json((SOP_DIR / "reimbursement.answer.json").read_text()), sentences).draft


def status(draft, sentences, gid):
    report = run_checks(parse_bpmn(to_bpmn(draft, sentences).encode()), load_config())
    return next(r.status.value for r in report.results if r.gid == gid)


def fixes(result):
    return [(c.fix, c.element_id) for c in result.changes]


def test_a_clean_model_is_left_alone(base):
    result = repair(base)
    assert result.changes == [] and result.draft == base and result.added == set()


def test_adds_the_missing_question_mark(base, sentences):
    broken = base.model_copy(update={"gateways": [
        g.model_copy(update={"question": "Dokumen lengkap"}) if g.id == "G_Lengkap" else g for g in base.gateways]})
    assert status(broken, sentences, 34) == "violated"
    result = repair(broken)
    assert fixes(result) == [("question_mark", "G_Lengkap")]
    assert next(g for g in result.draft.gateways if g.id == "G_Lengkap").question == "Dokumen lengkap?"
    assert status(result.draft, sentences, 34) == "respected"
    assert result.changes[0].pesan.startswith("Tanda tanya ditambahkan")


def test_removes_a_gateway_that_decides_nothing(base, sentences):
    flows = [f for f in base.flows if not (f.source == "T_Isi" and f.target == "T_Lampir")]
    flows += [Flow(source="T_Isi", target="G_Lewat", label="", is_default=False),
              Flow(source="G_Lewat", target="T_Lampir", label="", is_default=False)]
    broken = base.model_copy(update={
        "gateways": [*base.gateways, Gateway(id="G_Lewat", kind="exclusive", question="", source_sentences=["K2"])],
        "flows": flows})
    assert status(broken, sentences, 20) == "violated"
    result = repair(broken)
    assert fixes(result) == [("pass_through_gateway", "G_Lewat")]
    assert "G_Lewat" not in {g.id for g in result.draft.gateways}
    assert any(f.source == "T_Isi" and f.target == "T_Lampir" for f in result.draft.flows)
    assert status(result.draft, sentences, 20) == "respected"


def test_makes_an_implicit_merge_explicit(base, sentences):
    # Without G_Masuk, the start event and the loop both flow straight into T_Isi.
    flows = [f for f in base.flows if "G_Masuk" not in (f.source, f.target)]
    flows += [Flow(source="E_Mulai", target="T_Isi", label="", is_default=False),
              Flow(source="T_Kembali", target="T_Isi", label="", is_default=False)]
    broken = base.model_copy(update={"gateways": [g for g in base.gateways if g.id != "G_Masuk"], "flows": flows})
    assert status(broken, sentences, 16) == "violated"
    result = repair(broken)
    assert [c.fix for c in result.changes] == ["implicit_merge"]
    join = next(g for g in result.draft.gateways if g.id in result.added)
    assert join.kind == "exclusive" and join.question == ""
    assert sorted(f.source for f in result.draft.flows if f.target == join.id) == ["E_Mulai", "T_Kembali"]
    assert status(result.draft, sentences, 16) == "respected"


def test_closes_a_dead_end_and_reports_it_as_a_gap(base, sentences):
    broken = base.model_copy(update={
        "events": [e for e in base.events if e.id != "E_Dibayar"],
        "flows": [f for f in base.flows if f.target != "E_Dibayar"]})
    result = repair(broken)
    assert [c.fix for c in result.changes] == ["dead_end"]
    end = next(e for e in result.draft.events if e.id in result.added)
    assert end.kind == "end" and end.name == "Kirim Bukti Transfer selesai"
    assert end.source_sentences == ["K10"]
    gap = result.draft.gaps[-1]
    assert (gap.origin, gap.rule, gap.source_sentences) == ("rule", "dead_end", ["K10"])
    assert status(result.draft, sentences, 12) == "respected"


def test_sets_the_default_only_when_a_branch_says_otherwise(base):
    def without_default(labels):
        return base.model_copy(update={"flows": [
            f.model_copy(update={"is_default": False, "label": labels.get(f.target, f.label)})
            if f.source == "G_Lengkap" else f for f in base.flows]})

    named = repair(without_default({"T_Kembali": "Selain itu"}))
    assert fixes(named) == [("default_flow", "G_Lengkap")]
    assert next(f for f in named.draft.flows if f.source == "G_Lengkap" and f.is_default).target == "T_Kembali"

    # "Ya" / "Tidak": which one is "otherwise" is the consultant's call, not ours.
    assert repair(without_default({})).changes == []


def test_an_implicit_split_with_conditions_gets_a_gateway_and_a_gap(base):
    flows = [f for f in base.flows if f.target != "G_Lengkap" and f.source != "G_Lengkap"]
    flows += [Flow(source="T_Periksa", target="T_Nilai", label="Lengkap", is_default=False),
              Flow(source="T_Periksa", target="T_Kembali", label="Belum lengkap", is_default=False)]
    result = repair(base.model_copy(update={"gateways": [g for g in base.gateways if g.id != "G_Lengkap"],
                                            "flows": flows}))
    assert [c.fix for c in result.changes] == ["implicit_split"]
    split = next(g for g in result.draft.gateways if g.id in result.added)
    assert sorted(f.label for f in result.draft.flows if f.source == split.id) == ["Belum lengkap", "Lengkap"]
    assert [g.rule for g in result.draft.gaps if g.origin == "rule"] == ["split_without_question"]


def test_an_implicit_split_without_conditions_is_only_a_gap(base):
    flows = [f for f in base.flows if f.target != "G_Lengkap" and f.source != "G_Lengkap"]
    flows += [Flow(source="T_Periksa", target="T_Nilai", label="", is_default=False),
              Flow(source="T_Periksa", target="T_Kembali", label="", is_default=False)]
    broken = base.model_copy(update={"gateways": [g for g in base.gateways if g.id != "G_Lengkap"], "flows": flows})
    result = repair(broken)
    assert result.changes == [] and result.added == set()  # parallel or a choice? The SOP does not say.
    assert [g.rule for g in result.draft.gaps if g.origin == "rule"] == ["unclear_split"]


def test_the_pipeline_shows_score_before_and_after(base, sentences):
    from runut.llm import Settings
    from runut.pipeline import STEPS, run_sop

    broken = base.model_copy(update={"gateways": [
        g.model_copy(update={"question": "Klaim disetujui"}) if g.id == "G_Setuju" else g for g in base.gateways]})
    events = []
    r = run_sop((SOP_DIR / "reimbursement.txt").read_bytes(), filename="sop.txt",
                settings=Settings("gemini", "x", "high"), cache_dir=SOP_DIR / ".none", draft=broken,
                on_step=lambda step, phase, detail: events.append((step, phase, detail)))
    assert STEPS == ("read", "ai", "check", "draw", "repair")
    assert r.report_before.score.value < r.report.score.value
    assert [c.fix for c in r.changes] == ["question_mark"]
    done = next(d for s, p, d in events if s == "repair" and p == "done")
    assert done == {"changes": 1, "before": r.report_before.score.rounded, "after": r.report.score.rounded}


def test_on_the_sample_answers_nothing_needs_a_safe_fix(sentences):
    from runut.llm import Settings
    from runut.pipeline import run_sop

    for name in ("reimbursement.answer.json", "reimbursement.answer.gemini.json"):
        draft = RunutDraft.model_validate_json((SOP_DIR / name).read_text())
        r = run_sop((SOP_DIR / "reimbursement.txt").read_bytes(), filename="sop.txt",
                    settings=Settings("gemini", "x", "high"), cache_dir=SOP_DIR / ".none", draft=draft)
        assert r.changes == () and r.report_before.score == r.report.score
