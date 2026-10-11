import json
import os
from pathlib import Path

import pytest

from clarity.parser import parse_bpmn
from runut.cli import main
from runut.llm import cache_key, settings_from_env
from runut.sop import load_sop, split_sentences

SOP_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "sop"
SOP = SOP_DIR / "reimbursement.txt"


@pytest.fixture
def cache(tmp_path, monkeypatch):
    """A cache that already holds the saved example answer for the sample SOP."""
    monkeypatch.delenv("RUNUT_MODEL", raising=False)
    monkeypatch.delenv("RUNUT_EFFORT", raising=False)
    monkeypatch.setenv("RUNUT_CACHE_DIR", str(tmp_path / "cache"))
    key = cache_key(split_sentences(load_sop(SOP)), settings_from_env())
    (tmp_path / "cache").mkdir()
    answer = json.loads((SOP_DIR / "reimbursement.answer.json").read_text())
    (tmp_path / "cache" / f"{key}.json").write_text(json.dumps({"key": key, "answer": answer}))
    return tmp_path / "cache"


def test_generate_from_cache_writes_bpmn_and_reports_the_gap(cache, tmp_path, capsys):
    out = tmp_path / "out.bpmn"
    assert main(["generate", str(SOP), "-o", str(out)]) == 0
    text = capsys.readouterr().out
    assert "saved answer" in text
    assert "4 gaps" in text and "tidak disetujui" in text
    assert "[AI]" in text and "[aturan]" in text
    assert "No safe repair needed" in text
    model = parse_bpmn(out)
    assert len(model.elements) == 16
    assert model.processes[0].name == "Prosedur Penggantian Biaya Perjalanan Dinas"  # the SOP's title


def test_gemini_provider_prints_the_free_tier_warning(cache, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("RUNUT_PROVIDER", "gemini")
    main(["generate", str(SOP), "-o", str(tmp_path / "out.bpmn")])
    captured = capsys.readouterr()
    assert ("Free tier: Google may use this text to improve its products. "
            "Use only sample or public SOPs, never confidential ones.") in captured.out + captured.err


def test_anthropic_provider_has_no_free_tier_warning(cache, tmp_path, capsys):
    main(["generate", str(SOP), "-o", str(tmp_path / "out.bpmn")])
    assert "Free tier" not in capsys.readouterr().out


def test_check_flag_prints_the_clarity_report(cache, tmp_path, capsys):
    assert main(["generate", str(SOP), "-o", str(tmp_path / "out.bpmn"), "--check"]) == 0
    text = capsys.readouterr().out
    assert "Clarity check:" in text and "Score" in text


def test_without_key_or_cache_it_stops_with_a_clear_message(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("RUNUT_CACHE_DIR", str(tmp_path / "empty"))
    assert main(["generate", str(SOP), "-o", str(tmp_path / "out.bpmn")]) == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err
    assert not (tmp_path / "out.bpmn").exists()


def test_fresh_ignores_the_cache(cache, tmp_path, capsys):
    # With --fresh the saved answer is skipped, so (without a key) it must stop.
    assert main(["generate", str(SOP), "-o", str(tmp_path / "out.bpmn"), "--fresh"]) == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err


def test_unknown_file_type_is_a_clear_error(tmp_path, capsys):
    bad = tmp_path / "sop.rtf"
    bad.write_text("x")
    assert main(["generate", str(bad), "-o", str(tmp_path / "out.bpmn")]) == 2
    assert ".txt, .pdf or .docx" in capsys.readouterr().err


@pytest.mark.live
@pytest.mark.skipif(os.environ.get("RUNUT_LIVE") != "1", reason="calls the real API; set RUNUT_LIVE=1")
def test_live_generation_on_the_sample_sop(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("RUNUT_CACHE_DIR", str(tmp_path / "cache"))
    out = tmp_path / "live.bpmn"
    assert main(["generate", str(SOP), "-o", str(out), "--fresh", "--check"]) == 0
    model = parse_bpmn(out)
    assert all(e.documentation and e.documentation.startswith("K") for e in model.elements)
    printed = capsys.readouterr().out
    assert "gap" in printed  # the SOP never says what happens to a rejected claim
    # Uses whichever RUNUT_PROVIDER is set (anthropic by default, or gemini).


def test_serve_binds_to_localhost_only(monkeypatch):
    calls = {}
    monkeypatch.setattr("uvicorn.run", lambda app, **kw: calls.update(kw))
    assert main(["serve", "--port", "8123"]) == 0
    assert calls["host"] == "127.0.0.1" and calls["port"] == 8123
