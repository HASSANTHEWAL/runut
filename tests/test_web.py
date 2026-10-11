import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from runut.web import GUARD_HEADER, MAX_UPLOAD, create_app

ROOT = Path(__file__).resolve().parents[1]
SOP = ROOT / "fixtures" / "sop" / "reimbursement.txt"
GOLDEN_BEFORE = ROOT / "fixtures" / "golden" / "manage_amendment_before.bpmn"
ANSWER_JSON = (ROOT / "fixtures" / "sop" / "reimbursement.answer.gemini.json").read_text()
GUARD = {GUARD_HEADER: "1"}
SECRET = "AQ.secret-test-key-never-shown"


class FakeGemini:
    """Stands in for google.genai.Client(); can be made to wait until released."""

    def __init__(self, gate: threading.Event | None = None):
        self.gate = gate
        self.interactions = SimpleNamespace(create=self._create)

    def _create(self, **kw):
        if self.gate:
            self.gate.wait(5)
        return SimpleNamespace(status="completed", output_text=ANSWER_JSON, model="gemini-3.6-flash", id="i",
                               errors=None, usage=SimpleNamespace(total_input_tokens=1, total_output_tokens=2))


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("RUNUT_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", SECRET)
    return tmp_path


def make(env, **kw):
    app = create_app(cache_dir=env / "cache", **kw)
    return TestClient(app, base_url="http://127.0.0.1:8000")


def wait_for(client, job_id, timeout=5):
    end = time.time() + timeout
    while time.time() < end:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["state"] != "running":
            return job
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def test_config_tells_the_provider_and_warning_but_never_the_key(env):
    c = make(env)
    r = c.get("/api/config")
    assert r.status_code == 200
    data = r.json()
    assert data["provider"] == "gemini" and data["model"] == "gemini-3.6-flash"
    assert data["warning"].startswith("Free tier: Google may use this text")
    assert data["max_upload_mb"] == 5
    assert data["accept"] == [".txt", ".pdf", ".docx", ".bpmn"]
    assert SECRET not in r.text and "API_KEY" not in r.text


def test_no_warning_for_anthropic(env, monkeypatch):
    monkeypatch.setenv("RUNUT_PROVIDER", "anthropic")
    assert make(env).get("/api/config").json()["warning"] is None


def test_post_without_the_guard_header_is_refused(env):
    # A web page on another site can send a plain form POST to localhost;
    # it cannot add a custom header without our permission (CORS preflight).
    r = make(env).post("/api/example")
    assert r.status_code == 403


def test_other_host_names_are_refused(env):
    c = TestClient(create_app(cache_dir=env / "cache"), base_url="http://evil.example")
    assert c.get("/api/config").status_code == 400


def test_check_a_bpmn_file(env):
    c = make(env)
    r = c.post("/api/check", headers=GUARD, files={"file": ("model.bpmn", GOLDEN_BEFORE.read_bytes())})
    assert r.status_code == 200
    result = r.json()
    assert result["kind"] == "bpmn" and result["sentences"] == []
    statuses = {g["gid"]: g["status"] for g in result["clarity"]["results"]}
    assert statuses[17] == "violated"
    g17 = next(g for g in result["clarity"]["results"] if g["gid"] == 17)
    assert g17["nama"] == "Tandai gateway eksklusif"
    assert g17["violations"][0]["pesan"].startswith("Gateway eksklusif") and g17["violations"][0]["saran"]
    assert result["clarity"]["score"]["checked"] == 22 and result["clarity"]["score"]["total"] == 50
    score = result["clarity"]["score"]
    assert score["rounded"] == int(score["value"] + 0.5)  # the web app shows this number as-is


def test_check_rejects_a_broken_bpmn(env):
    r = make(env).post("/api/check", headers=GUARD, files={"file": ("x.bpmn", b"<not-bpmn/>")})
    assert r.status_code == 422 and "BPMN" in r.json()["detail"]


@pytest.mark.parametrize("name", ["sop.exe", "sop.html", "model.xml", "noext"])
def test_only_allowed_file_types(env, name):
    c = make(env)
    for path in ("/api/check", "/api/generate"):
        r = c.post(path, headers=GUARD, files={"file": (name, b"x")})
        assert r.status_code == 415, (path, name)


def test_bpmn_goes_to_check_and_sop_to_generate(env):
    c = make(env)
    assert c.post("/api/check", headers=GUARD, files={"file": ("sop.txt", b"x")}).status_code == 415
    assert c.post("/api/generate", headers=GUARD, files={"file": ("m.bpmn", b"x")}).status_code == 415


def test_files_over_5_mb_are_refused(env):
    big = b"a" * (MAX_UPLOAD + 1)
    r = make(env).post("/api/generate", headers=GUARD, files={"file": ("big.txt", big)})
    assert r.status_code == 413


def test_generate_runs_the_five_steps_and_returns_the_model(env):
    c = make(env, client_factory=lambda settings: FakeGemini())
    r = c.post("/api/generate", headers=GUARD, files={"file": ("reimbursement.txt", SOP.read_bytes())})
    assert r.status_code == 202
    job = wait_for(c, r.json()["job_id"])
    assert job["state"] == "done", job
    assert [s["key"] for s in job["steps"]] == ["read", "ai", "check", "draw", "repair"]
    assert all(s["state"] == "done" and s["seconds"] is not None for s in job["steps"])
    result = job["result"]
    assert result["kind"] == "sop" and result["used"] == "ai"
    assert len(result["sentences"]) == 10 and len(result["elements"]) == 16
    assert result["elements"]["T_VerifikasiBukti"]["sources"] == ["K8"]
    assert result["gaps"][0] == {"description": result["gaps"][0]["description"], "sources": ["K6"],
                                 "origin": "ai", "rule": None}
    assert [(g["origin"], g["rule"]) for g in result["gaps"][1:]] == [
        ("rule", "check_without_decision"), ("rule", "deadline_without_late_path"), ("rule", "inferred_actor")]
    assert result["elements"]["T_TeruskanKlaim"]["actor_inferred"] is True
    assert result["elements"]["T_VerifikasiBukti"]["actor_inferred"] is False
    assert result["bpmn_xml"].startswith("<?xml")
    assert SECRET not in r.text + c.get(f"/api/jobs/{r.json()['job_id']}").text


def test_ai_error_is_reported_on_the_job(env, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY")
    c = make(env)
    r = c.post("/api/generate", headers=GUARD, files={"file": ("reimbursement.txt", SOP.read_bytes())})
    job = wait_for(c, r.json()["job_id"])
    assert job["state"] == "error" and "GEMINI_API_KEY" in job["error"]
    assert [s["state"] for s in job["steps"]][:2] == ["done", "failed"]


def test_only_one_ai_job_at_a_time(env):
    gate = threading.Event()
    c = make(env, client_factory=lambda settings: FakeGemini(gate))
    first = c.post("/api/generate", headers=GUARD, files={"file": ("a.txt", SOP.read_bytes())})
    assert first.status_code == 202
    second = c.post("/api/generate", headers=GUARD, files={"file": ("b.txt", SOP.read_bytes())})
    assert second.status_code == 409
    gate.set()
    assert wait_for(c, first.json()["job_id"])["state"] == "done"


def test_example_loads_the_saved_answer_at_once(env):
    r = make(env).post("/api/example", headers=GUARD)
    assert r.status_code == 200
    job = r.json()
    assert job["state"] == "done"
    assert job["result"]["used"] == "example" and len(job["result"]["elements"]) == 16
    assert job["result"]["filename"] == "reimbursement.txt"


def test_unknown_job_is_404(env):
    assert make(env).get("/api/jobs/nope").status_code == 404


def test_serves_the_built_frontend_with_safe_headers(env, tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<!doctype html><title>Runut</title>")
    r = make(env, static_dir=dist).get("/")
    assert r.status_code == 200 and "<title>Runut</title>" in r.text
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]


def test_a_running_step_already_shows_its_details():
    # The "Menunggu AI" card names the model while it waits, not only afterwards.
    from runut.web import Job, Step

    job = Job(id="j", steps=[Step(k) for k in ("read", "ai", "check", "draw")])
    job.on_step("ai", "start", {"provider": "gemini", "model": "gemini-3.6-flash"})
    ai = job.to_dict()["steps"][1]
    assert ai["state"] == "running" and ai["detail"]["model"] == "gemini-3.6-flash"
    job.on_step("ai", "done", {"used": "ai"})
    assert job.to_dict()["steps"][1]["detail"] == {"provider": "gemini", "model": "gemini-3.6-flash", "used": "ai"}


def test_repairs_show_score_before_and_after_and_a_change_log(env):
    import json as _json

    broken = _json.loads(ANSWER_JSON)
    for g in broken["gateways"]:
        if g["id"] == "G_KlaimDisetujui":
            g["question"] = "Apakah klaim disetujui"  # no "?"

    class Broken(FakeGemini):
        def _create(self, **kw):
            reply = super()._create(**kw)
            reply.output_text = _json.dumps(broken)
            return reply

    c = make(env, client_factory=lambda settings: Broken())
    r = c.post("/api/generate", headers=GUARD, files={"file": ("reimbursement.txt", SOP.read_bytes())})
    result = wait_for(c, r.json()["job_id"])["result"]
    assert result["clarity_before"]["score"]["value"] < result["clarity"]["score"]["value"]
    assert [ch["fix"] for ch in result["changes"]] == ["question_mark"]
    assert result["changes"][0]["pesan"].startswith("Tanda tanya ditambahkan")
    assert result["elements"]["G_KlaimDisetujui"]["name"] == "Apakah klaim disetujui?"


def test_example_needs_no_repair(env):
    result = make(env).post("/api/example", headers=GUARD).json()["result"]
    assert result["changes"] == []
    assert result["clarity_before"]["score"] == result["clarity"]["score"]
    assert not any(e["added"] for e in result["elements"].values())
