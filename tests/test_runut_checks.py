import json
from pathlib import Path

import pytest

from runut.checks import clean
from runut.schema import RunutDraft
from runut.sop import load_sop, split_sentences

SOP_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "sop"


@pytest.fixture
def sentences():
    return split_sentences(load_sop(SOP_DIR / "reimbursement.txt"))


@pytest.fixture
def answer() -> dict:
    return json.loads((SOP_DIR / "reimbursement.answer.json").read_text())


def test_saved_answer_matches_the_schema(answer):
    draft = RunutDraft.model_validate(answer)
    assert len(draft.tasks) == 10
    assert draft.gaps[0].source_sentences == ["K6"]  # the rejection path: a gap on purpose


def test_invalid_xml_ids_are_repaired_and_flows_follow(answer, sentences):
    # The SDK only checks patterns after the answer arrives, so a bad ID would
    # throw away a paid answer. Our checks repair it instead.
    answer["tasks"][0]["id"] = "1 isi formulir"
    for f in answer["flows"]:
        if f["source"] == "T_Isi":
            f["source"] = "1 isi formulir"
        if f["target"] == "T_Isi":
            f["target"] = "1 isi formulir"
    result = clean(RunutDraft.model_validate(answer), sentences)
    new_id = result.draft.tasks[0].id
    assert new_id == "E_1_isi_formulir"
    assert sum(1 for f in result.draft.flows if new_id in (f.source, f.target)) == 2
    assert any("renamed" in d for d in result.dropped)


def test_schema_has_no_optional_fields():
    # Structured outputs allow at most 24 optional fields, and put optional
    # fields last; all-required keeps the order as written.
    schema = RunutDraft.model_json_schema()
    for name, part in [("RunutDraft", schema), *schema["$defs"].items()]:
        assert set(part["required"]) == set(part["properties"]), name


def test_clean_answer_passes_unchanged(answer, sentences):
    result = clean(RunutDraft.model_validate(answer), sentences)
    assert result.dropped == []
    assert result.draft == RunutDraft.model_validate(answer)


def test_unknown_sentence_ids_are_removed(answer, sentences):
    answer["tasks"][0]["source_sentences"] = ["K2", "K99"]
    result = clean(RunutDraft.model_validate(answer), sentences)
    assert result.draft.tasks[0].source_sentences == ["K2"]
    assert any("K99" in d for d in result.dropped)


def test_element_without_real_source_is_dropped_and_becomes_a_gap(answer, sentences):
    answer["tasks"].append({"id": "T_Arsip", "name": "Arsipkan Klaim", "actor": "Bagian Keuangan",
                            "source_sentences": ["K42"]})
    answer["flows"].append({"source": "T_BuktiTf", "target": "T_Arsip", "label": "", "is_default": False})
    result = clean(RunutDraft.model_validate(answer), sentences)
    assert "T_Arsip" not in {t.id for t in result.draft.tasks}
    # Its flow now points nowhere, so it is dropped too.
    assert all(f.target != "T_Arsip" for f in result.draft.flows)
    gaps = " ".join(g.description for g in result.draft.gaps)
    assert "Arsipkan Klaim" in gaps and "T_BuktiTf -> T_Arsip" in gaps


def test_flow_to_missing_element_is_dropped_and_becomes_a_gap(answer, sentences):
    answer["flows"].append({"source": "G_Setuju", "target": "T_Hilang", "label": "Ya", "is_default": False})
    result = clean(RunutDraft.model_validate(answer), sentences)
    assert all(f.target != "T_Hilang" for f in result.draft.flows)
    assert any("T_Hilang" in g.description for g in result.draft.gaps)


def test_duplicate_ids_keep_the_first(answer, sentences):
    answer["events"].append({"id": "T_Isi", "kind": "end", "name": "Selesai", "source_sentences": ["K10"]})
    result = clean(RunutDraft.model_validate(answer), sentences)
    assert [e.id for e in result.draft.events].count("T_Isi") == 0
    assert any("T_Isi" in d for d in result.dropped)


def test_task_actor_missing_from_actors_is_added(answer, sentences):
    answer["tasks"][0]["actor"] = "Sekretaris"
    result = clean(RunutDraft.model_validate(answer), sentences)
    assert "Sekretaris" in result.draft.actors


def test_gap_sentence_ids_are_checked_too(answer, sentences):
    answer["gaps"][0]["source_sentences"] = ["K6", "K77"]
    result = clean(RunutDraft.model_validate(answer), sentences)
    assert result.draft.gaps[0].source_sentences == ["K6"]
