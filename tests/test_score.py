from clarity.framework import CheckResult, Guideline, Outcome, Status, Violation, run_guideline
from clarity.model import Model
from clarity.score import compute_score


def result(status):
    return CheckResult(gid=1, name="x", category="General", status=status, violations=())


def test_score_counts_needs_review_as_half():
    results = [result(Status.RESPECTED), result(Status.RESPECTED),
               result(Status.VIOLATED), result(Status.NEEDS_REVIEW)]
    score = compute_score(results)
    assert score.value == 62.5  # (2 + 0.5) / 4
    assert score.applicable == 4


def test_not_applicable_is_left_out_of_the_score():
    score = compute_score([result(Status.RESPECTED), result(Status.NOT_APPLICABLE)])
    assert score.value == 100
    assert score.applicable == 1
    assert score.checked == 2


def test_summary_always_says_how_many_of_50_were_checked():
    score = compute_score([result(Status.RESPECTED), result(Status.VIOLATED), result(Status.NOT_APPLICABLE)])
    assert score.summary() == "Score 50 (3 of 50 guidelines checked, 2 applied)"


def test_half_points_round_up_everywhere():
    # 62.5 must read 63 in the CLI and in the web app alike (Python's round()
    # would give 62, JavaScript's Math.round 63).
    results = [result(Status.RESPECTED), result(Status.RESPECTED),
               result(Status.VIOLATED), result(Status.NEEDS_REVIEW)]
    score = compute_score(results)
    assert score.rounded == 63
    assert score.summary().startswith("Score 63 ")


def test_no_applicable_guideline_gives_no_score():
    score = compute_score([result(Status.NOT_APPLICABLE)])
    assert score.value is None
    assert score.summary().startswith("Score n/a")


def test_runner_skips_check_when_guideline_does_not_apply():
    def must_not_run(model, config):
        raise AssertionError("check() must not run when applies() is False")

    g = Guideline(gid=99, name="x", category="General", applies=lambda m: False, check=must_not_run)
    assert run_guideline(g, Model(), {}).status is Status.NOT_APPLICABLE


def test_runner_passes_own_config_section_and_sorts_violations():
    seen = {}

    def check(model, config):
        seen.update(config)
        return Outcome.from_violations([Violation("b", "m"), Violation("a", "m")])

    g = Guideline(gid=2, name="x", category="General", applies=lambda m: True, check=check)
    r = run_guideline(g, Model(), {"id02": {"max_size": 31}, "id03": {"other": 1}})
    assert seen == {"max_size": 31}
    assert [v.element_id for v in r.violations] == ["a", "b"]
    assert r.status is Status.VIOLATED
