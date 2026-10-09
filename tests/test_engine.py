from clarity.engine import load_config, run_checks
from clarity.parser import parse_bpmn


def test_same_input_gives_same_output(fixture_path):
    config = load_config()
    path = fixture_path("checks/id34_bad.bpmn")
    assert run_checks(parse_bpmn(path), config) == run_checks(parse_bpmn(path), config)


def test_results_are_ordered_by_guideline_id(fixture_path):
    report = run_checks(parse_bpmn(fixture_path("parser/valid.bpmn")), load_config())
    gids = [r.gid for r in report.results]
    assert gids == sorted(gids)
