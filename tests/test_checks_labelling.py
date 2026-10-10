from clarity.framework import Status
from helpers import ids, run


def test_id27_clean_labels_respected():
    r = run(27, "id27_good")
    assert r.status is Status.RESPECTED
    assert r.partial  # only the code part is implemented


def test_id27_conjunctions_type_words_and_abbreviations_violated():
    r = run(27, "id27_bad")
    assert r.status is Status.VIOLATED
    assert ids(r) == {"Start", "T_Conj", "T_Type", "T_Caps", "T_Dot", "T_Or"}
    found = {v.element_id: v.measured for v in r.violations}
    assert found["T_Conj"] == "dan"
    assert found["T_Caps"] == "HRD"
    assert found["T_Dot"] == "Req."


def test_id30_unique_labels_respected():
    r = run(30, "id30_good")
    assert r.status is Status.RESPECTED
    assert r.partial


def test_id30_missing_and_duplicate_labels_violated():
    r = run(30, "id30_bad")
    assert r.status is Status.VIOLATED
    assert ids(r) == {"T_NoName", "T_Dup1", "T_Dup2"}


def test_id34_question_labels_and_labelled_branches_respected():
    assert run(34, "id34_good").status is Status.RESPECTED


def test_id34_bad_xor_labels_violated():
    r = run(34, "id34_bad")
    assert r.status is Status.VIOLATED
    # Gw_NoQ: no "?"; F_Yes: unlabelled branch (F_No is default, so allowed);
    # Gw_Join: join has a label; Gw_NoLabel: split without label.
    assert ids(r) == {"Gw_NoQ", "F_Yes", "Gw_Join", "Gw_NoLabel"}


def test_id27_checks_gateway_labels_too():
    # Paper section 6.1.4: the XOR gateway "Req. accepted?" breaks ID 27 because
    # of the abbreviation, while it is a correct question label for ID 34.
    r = run(27, "id27_gateway")
    assert r.status is Status.VIOLATED
    assert {(v.element_id, v.measured) for v in r.violations} == {("Gw_Req", "Req.")}
    assert run(34, "id27_gateway").status is Status.RESPECTED


def test_id27_final_full_stop_is_punctuation():
    # "Cek data." and "Periksa stok." end a sentence; they are not abbreviations.
    # A known abbreviation at the end ("dll.") and a dotted word in the middle
    # ("Req.") are still flagged, and so is an all-caps word before the stop.
    r = run(27, "id27_final_stop")
    assert r.status is Status.VIOLATED
    assert {(v.element_id, v.measured) for v in r.violations} == {
        ("T_Dll", "dll."),
        ("T_Mid", "Req."),
        ("T_CapsEnd", "HRD"),
    }


def test_id26_short_labels_and_few_annotations_respected():
    r = run(26, "id26_good")
    assert r.status is Status.RESPECTED
    assert r.partial  # only the code part; AI judges the rest (Phase 5)


def test_id26_long_label_is_a_candidate():
    r = run(26, "id26_bad")
    assert r.status is Status.NEEDS_REVIEW
    assert {(v.element_id, v.measured) for v in r.violations} == {("T_Long", 9)}


def test_id26_many_annotations_is_a_candidate():
    r = run(26, "id26_notes")
    assert r.status is Status.NEEDS_REVIEW
    assert ids(r) == {"Proc_1"}


def test_id32_distinct_labels_when_several_end_events_respected():
    assert run(32, "id32_good").status is Status.RESPECTED


def test_id32_unlabelled_and_same_labelled_events_violated():
    r = run(32, "id32_bad")
    assert r.status is Status.VIOLATED
    assert ids(r) == {"Start_A", "End_1", "End_2"}  # Start_B has its own label


def test_id32_one_start_and_one_end_is_not_applicable():
    assert run(32, "id27_good").status is Status.NOT_APPLICABLE
