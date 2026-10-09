from clarity.framework import Status
from helpers import ids, run


def test_id02_31_nodes_is_respected():
    assert run(2, "id02_good").status is Status.RESPECTED


def test_id02_32_nodes_is_violated():
    r = run(2, "id02_bad")
    assert r.status is Status.VIOLATED
    (v,) = r.violations
    assert (v.element_id, v.measured, v.threshold) == ("Proc_1", 32, 31)
    assert v.suggestion


def test_id08_documented_activities_respected():
    assert run(8, "id08_good").status is Status.RESPECTED


def test_id08_missing_or_blank_documentation_violated():
    r = run(8, "id08_bad")
    assert r.status is Status.VIOLATED
    assert ids(r) == {"Task_NoDoc", "Task_EmptyDoc"}


def test_id12_process_and_subprocess_have_start_and_end():
    assert run(12, "id12_good").status is Status.RESPECTED


def test_id12_missing_start_or_end_violated():
    r = run(12, "id12_bad")
    assert r.status is Status.VIOLATED
    # process has no end; sub-process has neither start nor end
    assert ids(r) == {"Proc_1", "Sub_1"}
    assert len(r.violations) == 3


def test_id13_one_start_event_respected_event_subprocess_ignored():
    assert run(13, "id13_good").status is Status.RESPECTED


def test_id13_two_start_events_violated():
    r = run(13, "id13_bad")
    assert r.status is Status.VIOLATED
    assert ids(r) == {"Start_Web", "Start_Phone"}
    assert all(v.measured == 2 and v.threshold == 1 for v in r.violations)
