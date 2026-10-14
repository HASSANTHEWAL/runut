"""Gap questions: each open gap becomes a multiple-choice question; an answer
becomes a source sentence J1, J2, ... and the model is regenerated from it.

The provider is faked (claude-code with a fake runner); nothing is called."""

import copy
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from runut.answers import UserAnswer, answer_sentence, next_answer_id
from runut.llm import ANSWERS_NOTE, Settings
from runut.pipeline import run_model
from runut.questions import GapQuestions, ask_gap_questions, gap_ids
from runut.schema import RunutDraft
from runut.sop import load_sop, split_sentences

SOP_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "sop"
SENTENCES = split_sentences(load_sop(SOP_DIR / "pengadaan-barang.txt"))
FIRST = json.loads((SOP_DIR / "pengadaan-barang.answer.claude-code.json").read_text())
CC = Settings(provider="claude-code", model="sonnet", effort="high", timeout=240)
WHEN = datetime(2026, 10, 14, 9, 30, tzinfo=timezone.utc)


class QueueRunner:
    """A fake Claude Code CLI: each call returns the next structured answer."""

    def __init__(self, *answers):
        self.answers, self.calls = list(answers), []

    def run(self, args, *, input, timeout, cwd, env):
        self.calls.append({"args": args, "input": input})
        body = {"type": "result", "is_error": False, "result": "", "session_id": "s",
                "structured_output": self.answers.pop(0), "usage": {}}
        return subprocess.CompletedProcess(args, 0, json.dumps(body), "")


def first_run(tmp_path):
    return run_model(SENTENCES, filename="pengadaan-barang.txt", settings=CC, cache_dir=tmp_path,
                     client=QueueRunner(FIRST))


def k13_gap_id(result):
    return next(gid for gid, g in gap_ids(result.draft.gaps) if g.source_sentences == ["K13"])


def answered_model():
    """The AI's new model: after "Menyetujui Pemasok Terpilih", a decision whose
    "Tidak" branch goes back to choosing another supplier (from J1)."""
    d = copy.deepcopy(FIRST)
    d["gateways"].append({"id": "G_Direktur", "kind": "exclusive",
                          "question": "Apakah Direktur Keuangan menyetujui pemasok?", "source_sentences": ["K13", "J1"]})
    d["tasks"].append({"id": "T_PilihLain", "name": "Memilih Pemasok Lain", "actor": "Bagian Pengadaan",
                       "source_sentences": ["J1"]})
    d["flows"] = [f for f in d["flows"] if not (f["source"] == "T_Setuju" and f["target"] == "G_JoinSetuju")]
    d["flows"] += [
        {"source": "T_Setuju", "target": "G_Direktur", "label": "", "is_default": False},
        {"source": "G_Direktur", "target": "G_JoinSetuju", "label": "Ya", "is_default": True},
        {"source": "G_Direktur", "target": "T_PilihLain", "label": "Tidak", "is_default": False},
        {"source": "T_PilihLain", "target": "T_Pilih", "label": "", "is_default": False},
    ]
    # The AI still mentions the K13 gap: it must be closed by the answer anyway.
    return d


# ---- questions ------------------------------------------------------------

def test_gap_ids_come_from_the_gap_not_its_place(tmp_path):
    r = first_run(tmp_path)
    ids = [gid for gid, _ in gap_ids(r.draft.gaps)]
    assert len(set(ids)) == len(ids) and all(i.startswith("C") for i in ids)
    # The same gap keeps its id when the list around it changes (after a regeneration).
    k13 = k13_gap_id(r)
    shorter = [g for g in r.draft.gaps if g.source_sentences != ["K8"]]
    assert dict((g.source_sentences[0], gid) for gid, g in gap_ids(shorter))["K13"] == k13


def test_questions_come_from_the_same_provider_and_are_validated(tmp_path):
    r = first_run(tmp_path)
    k13 = k13_gap_id(r)
    runner = QueueRunner({"questions": [
        {"gap_id": k13, "question": "Apa yang terjadi jika Direktur Keuangan tidak menyetujui pemasok?",
         "options": ["Bagian Pengadaan memilih pemasok lain", "Pengadaan dibatalkan", "Lainnya",
                     "Bagian Pengadaan memilih pemasok lain", "Diajukan ke Direktur Utama"]},
        {"gap_id": "C99", "question": "Tidak ada?", "options": ["a", "b"]},
    ]})
    questions = ask_gap_questions(r.draft.gaps, r.sentences, settings=CC, cache_dir=tmp_path, client=runner)
    assert [q.gap_id for q in questions] == [k13]  # unknown gap ids are dropped
    q = questions[0]
    # "Lainnya" is ours (with a text box), duplicates go, at most 3 options.
    assert q.options == ["Bagian Pengadaan memilih pemasok lain", "Pengadaan dibatalkan", "Diajukan ke Direktur Utama"]
    (call,) = runner.calls
    args = call["args"]
    assert json.loads(args[args.index("--json-schema") + 1]) == GapQuestions.model_json_schema()
    assert f"{k13} [K13]: SOP tidak menyebut apa yang terjadi jika Direktur Keuangan" in call["input"]
    assert "K13: Jika nilai pengadaan lebih dari Rp 50.000.000" in call["input"]


def test_the_schema_cannot_preselect_an_answer():
    text = json.dumps(GapQuestions.model_json_schema()).casefold()
    for word in ("recommend", "default", "selected", "best", "correct"):
        assert word not in text


def test_questions_are_cached(tmp_path):
    r = first_run(tmp_path)
    reply = {"questions": [{"gap_id": k13_gap_id(r), "question": "Q?", "options": ["a", "b"]}]}
    ask_gap_questions(r.draft.gaps, r.sentences, settings=CC, cache_dir=tmp_path, client=QueueRunner(reply))
    again = QueueRunner()
    assert ask_gap_questions(r.draft.gaps, r.sentences, settings=CC, cache_dir=tmp_path, client=again)[0].gap_id == k13_gap_id(r)
    assert again.calls == []


# ---- answers --------------------------------------------------------------

def k13_answer(r):
    gid = k13_gap_id(r)
    gap = dict(gap_ids(r.draft.gaps))[gid]
    return UserAnswer(id=next_answer_id([]), gap_id=gid, gap_sources=gap.source_sentences, gap_origin=gap.origin,
                      gap_rule=gap.rule, gap_description=gap.description,
                      question="Apa yang terjadi jika Direktur Keuangan tidak menyetujui pemasok?",
                      answer="Bagian Pengadaan memilih pemasok lain", choice="option", by="Dayyan", at=WHEN)


def test_an_answer_becomes_source_sentence_j1(tmp_path):
    a = k13_answer(first_run(tmp_path))
    assert a.id == "J1" and next_answer_id([a]) == "J2"
    s = answer_sentence(a)
    assert s.id == "J1"
    assert s.text == ("Jawaban pengguna untuk celah K13: Apa yang terjadi jika Direktur Keuangan tidak "
                      "menyetujui pemasok? Bagian Pengadaan memilih pemasok lain")


def test_answering_k13_regenerates_with_a_path_citing_j1_and_closes_the_gap(tmp_path):
    r0 = first_run(tmp_path)
    answer = k13_answer(r0)
    runner = QueueRunner(answered_model())
    r1 = run_model(SENTENCES, filename="pengadaan-barang.txt", settings=CC, cache_dir=tmp_path,
                   client=runner, answers=[answer])

    # The AI was given the SOP plus J1, and told how to use it.
    prompt = runner.calls[0]["input"]
    assert "J1: Jawaban pengguna untuk celah K13:" in prompt and ANSWERS_NOTE in prompt
    # J1 is a real source sentence now: nothing citing it was dropped.
    assert r1.dropped == []
    assert [s.id for s in r1.sentences][-1] == "J1"
    citing = {t.id for t in r1.draft.tasks if "J1" in t.source_sentences}
    citing |= {g.id for g in r1.draft.gateways if "J1" in g.source_sentences}
    assert {"T_PilihLain", "G_Direktur"} <= citing
    # The K13 gap is answered by J1, so it is no longer open.
    k13 = [g for g in r1.draft.gaps if g.source_sentences == ["K13"]]
    assert k13 and all(g.answered_by == "J1" for g in k13)
    assert not [g for g in r1.draft.gaps if g.answered_by is None and "K13" in g.source_sentences]
    # The other gaps stay open.
    assert sum(g.answered_by is None for g in r1.draft.gaps) == sum(g.answered_by is None for g in r0.draft.gaps) - 1
    assert r1.answers == (answer,)
    # Gap rules, repair and Clarity ran again on the new model.
    assert r1.report.score.value is not None and r1.report_before is not None


def test_a_gap_answered_once_stays_answered_after_the_next_answer(tmp_path):
    r0 = first_run(tmp_path)
    j1 = k13_answer(r0)
    r1 = run_model(SENTENCES, filename="p.txt", settings=CC, cache_dir=tmp_path,
                   client=QueueRunner(answered_model()), answers=[j1])
    k17 = next((gid, g) for gid, g in gap_ids(r1.draft.gaps) if g.source_sentences == ["K17"])
    j2 = UserAnswer(id=next_answer_id([j1]), gap_id=k17[0], gap_sources=["K17"], gap_origin="ai", gap_rule=None,
                    gap_description=k17[1].description, question="Jika barang tidak sesuai?",
                    answer="Barang dikembalikan ke pemasok", choice="other", by="Dayyan", at=WHEN)
    r2 = run_model(SENTENCES, filename="p.txt", settings=CC, cache_dir=tmp_path,
                   client=QueueRunner(answered_model()), answers=[j1, j2])
    by = {tuple(g.source_sentences): g.answered_by for g in r2.draft.gaps}
    assert by[("K13",)] == "J1" and by[("K17",)] == "J2"
    assert [s.id for s in r2.sentences][-2:] == ["J1", "J2"]


def test_an_answered_gap_stays_visible_when_the_ai_drops_it(tmp_path):
    # The prompt tells the AI not to report a gap a J-sentence answers. The gap
    # must still show as "dijawab J1", with the same id as before.
    r0 = first_run(tmp_path)
    answer = k13_answer(r0)
    model = answered_model()
    model["gaps"] = [g for g in model["gaps"] if g["source_sentences"] != ["K13"]]
    r1 = run_model(SENTENCES, filename="p.txt", settings=CC, cache_dir=tmp_path,
                   client=QueueRunner(model), answers=[answer])
    k13 = [(gid, g) for gid, g in gap_ids(r1.draft.gaps) if g.source_sentences == ["K13"]]
    assert len(k13) == 1
    gid, gap = k13[0]
    assert gap.answered_by == "J1" and gid == answer.gap_id and gap.description == answer.gap_description
