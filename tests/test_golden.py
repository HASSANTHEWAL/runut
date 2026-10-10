"""Golden test: Clarity must agree with the paper's own case study.

Corradini et al. (2018), section 6.1, "Manage Amendment": Fig. 3 is the
model before re-design (violations marked), Fig. 4 the model after.
Fixtures rebuilt in fixtures/golden/ (see the comment at the top of each).
"""

from pathlib import Path

import pytest

from clarity.checks import ALL_GUIDELINES
from clarity.engine import load_config, run_checks
from clarity.framework import Status
from clarity.parser import parse_bpmn

GOLDEN = Path(__file__).resolve().parents[1] / "fixtures" / "golden"
V, R, NR = Status.VIOLATED, Status.RESPECTED, Status.NEEDS_REVIEW
PROBLEM = {V, NR}  # the paper does not say which of the two, only "not met"

# Every guideline the paper discusses in section 6.1.
PAPER_IDS = {4, 8, 10, 14, 17, 19, 22, 24, 26, 27, 32, 50}
# Ones Clarity does not check yet. They must never show up as passed.
NOT_IMPLEMENTED = {4: "Apply symmetric modelling (6.1.5: traded off against ID 14)"}

# Before (Fig. 3): allowed statuses, and the elements the paper marks.
BEFORE = {
    8: (PROBLEM, None),  # 6.1.6; the paper names only one activity
    10: (PROBLEM, {"Pool_Beneficiaries"}),
    14: (PROBLEM, {"End_Accepted", "End_NotAccepted"}),
    17: (PROBLEM, {"Gw_Join"}),
    19: ({V}, {"Gw_Accepted"}),
    22: (PROBLEM, {"Gw_Accepted"}),
    24: (PROBLEM, {"T_SendCommission"}),
    26: (PROBLEM, {"T_Discuss"}),
    27: (PROBLEM, {"Gw_Accepted"}),
    32: (PROBLEM, {"End_Accepted", "End_NotAccepted"}),
    50: (PROBLEM, {"T_Discuss"}),
}

# After (Fig. 4): fixed, except ID 14 (a person must confirm the three end
# events are distinct) and ID 19 (kept on purpose, see section 6.1).
AFTER = {
    8: {R}, 10: {R}, 14: {NR}, 17: {R}, 19: {V}, 22: {R},
    24: {R}, 26: {R}, 27: {R}, 32: {R}, 50: {R},
}


def _results(name: str) -> dict:
    report = run_checks(parse_bpmn(GOLDEN / f"manage_amendment_{name}.bpmn"), load_config())
    return {r.gid: r for r in report.results}


@pytest.fixture(scope="module")
def before():
    return _results("before")


@pytest.fixture(scope="module")
def after():
    return _results("after")


@pytest.mark.parametrize("gid", sorted(BEFORE))
def test_before_matches_fig3(before, gid):
    allowed, marked = BEFORE[gid]
    result = before[gid]
    assert result.status in allowed, f"ID {gid}: {result.status}"
    if marked is not None:
        assert {v.element_id for v in result.violations} == marked


@pytest.mark.parametrize("gid", sorted(AFTER))
def test_after_matches_fig4(after, gid):
    assert after[gid].status in AFTER[gid], f"ID {gid}: {after[gid].status}"


def test_every_paper_guideline_is_checked_or_listed_as_not_implemented():
    assert set(BEFORE) | set(NOT_IMPLEMENTED) == PAPER_IDS
    assert set(AFTER) | set(NOT_IMPLEMENTED) == PAPER_IDS


def test_not_implemented_ids_are_really_not_registered(before):
    # If someone adds ID 4, this fails until its expected result from the
    # paper is written into BEFORE and AFTER above.
    registered = {g.gid for g in ALL_GUIDELINES}
    assert not set(NOT_IMPLEMENTED) & registered
    assert not set(NOT_IMPLEMENTED) & set(before)
