import json
from pathlib import Path

import pytest

from clarity.parser import parse_bpmn
from runut.llm import RunutError, Settings, cache_key
from runut.pipeline import STEPS, run_sop
from runut.schema import RunutDraft
from runut.sop import load_sop, split_sentences

SOP_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "sop"
SOP = SOP_DIR / "reimbursement.txt"
SETTINGS = Settings(provider="gemini", model="gemini-3.6-flash", effort="high")
ANSWER = RunutDraft.model_validate_json((SOP_DIR / "reimbursement.answer.gemini.json").read_text())


def test_steps_are_reported_in_order_with_a_saved_answer(tmp_path):
    events = []
    result = run_sop(SOP.read_bytes(), filename="reimbursement.txt", settings=SETTINGS,
                     cache_dir=tmp_path, draft=ANSWER, on_step=lambda *e: events.append(e[:2]))
    assert STEPS == ("read", "ai", "check", "draw", "repair")
    assert events == [(s, phase) for s in STEPS for phase in ("start", "done")]
    assert result.used == "example"
    assert len(result.sentences) == 10
    assert result.process_name == "Prosedur Penggantian Biaya Perjalanan Dinas"
    model = parse_bpmn(result.bpmn_xml.encode())
    assert len(model.elements) == 16
    assert result.report.score.value == pytest.approx(92, abs=1)


def test_uses_the_cache_like_the_cli(tmp_path):
    sentences = split_sentences(load_sop(SOP))
    key = cache_key(sentences, SETTINGS)
    (tmp_path / f"{key}.json").write_text(json.dumps({"key": key, "answer": ANSWER.model_dump(mode="json")}))
    result = run_sop(SOP.read_bytes(), filename="reimbursement.txt", settings=SETTINGS, cache_dir=tmp_path)
    assert result.used == "cache"


def test_step_details_say_what_happened(tmp_path):
    details = {}
    run_sop(SOP.read_bytes(), filename="reimbursement.txt", settings=SETTINGS, cache_dir=tmp_path,
            draft=ANSWER, on_step=lambda step, phase, detail: details.__setitem__(step, detail) if phase == "done" else None)
    assert details["read"] == {"sentences": 10, "answers": 0}
    # 1 gap from the AI (K6) + 3 from our rules (K8 check, K2 deadline, K7 actor).
    assert details["check"] == {"dropped": 0, "gaps": 4, "gaps_ai": 1, "gaps_rule": 3}
    assert details["draw"]["lanes"] == 3 and details["draw"]["score"] == pytest.approx(92, abs=1)


def test_reads_docx_and_pdf_bytes_by_file_name(tmp_path):
    import docx

    doc = docx.Document()
    doc.add_paragraph("Karyawan mengisi formulir.")
    path = tmp_path / "a.docx"
    doc.save(path)
    with pytest.raises(RunutError, match="saved answer"):  # gets as far as the AI step
        run_sop(path.read_bytes(), filename="a.docx", settings=SETTINGS, cache_dir=tmp_path)


def test_empty_sop_is_a_clear_error(tmp_path):
    with pytest.raises(RunutError, match="No text"):
        run_sop(b"   \n", filename="kosong.txt", settings=SETTINGS, cache_dir=tmp_path)
