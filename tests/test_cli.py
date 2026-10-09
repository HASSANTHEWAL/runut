import json

from clarity.cli import main


def test_check_prints_status_elements_and_score(fixture_path, capsys):
    assert main(["check", str(fixture_path("checks/id19_two_ends.bpmn"))]) == 0
    out = capsys.readouterr().out
    assert "Balance gateways" in out
    assert "Xor_Approved" in out
    assert "(code part only)" in out
    assert "of 50 guidelines checked" in out


def test_json_output(fixture_path, capsys):
    main(["check", "--json", str(fixture_path("checks/id19_two_ends.bpmn"))])
    data = json.loads(capsys.readouterr().out)
    assert data["score"]["total"] == 50
    statuses = {r["gid"]: r["status"] for r in data["results"]}
    assert statuses[19] == "violated"


def test_unsafe_file_gives_error_exit_code(fixture_path, capsys):
    assert main(["check", str(fixture_path("parser/xxe.bpmn"))]) == 2
    assert "Unsafe XML" in capsys.readouterr().err


def test_missing_file_gives_error_exit_code(capsys):
    assert main(["check", "does_not_exist.bpmn"]) == 2
