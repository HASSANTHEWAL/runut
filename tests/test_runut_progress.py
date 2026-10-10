import time

from runut.progress import waiting


def test_prints_at_once_and_then_while_it_waits(capsys):
    with waiting("Gemini", limit=90, every=0.05):
        time.sleep(0.18)
    err = capsys.readouterr().err
    assert err.startswith("Waiting for Gemini… (time limit 90 s)")
    assert "still waiting" in err


def test_quick_answer_prints_only_the_first_line(capsys):
    with waiting("Claude", limit=90, every=10):
        pass
    assert capsys.readouterr().err.count("\n") == 1
