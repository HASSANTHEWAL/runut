"""Web API for the Runut + Clarity demo (FastAPI), served on localhost only.

    GET  /api/config        provider, model, free-tier warning; never the key
    POST /api/check         .bpmn -> Clarity report
    POST /api/generate      SOP (.txt/.pdf/.docx) -> job id (AI may take 1-2 min)
    GET  /api/jobs/{id}     the job's four steps, then the result
    POST /api/example       the saved example answer, at once, no AI call
    GET  /api/analyses/{id}            the analysis's current result
    POST /api/analyses/{id}/questions  open gaps -> multiple-choice questions (job)
    POST /api/analyses/{id}/answers    an answer -> J-sentence, model regenerated (job)

Safety:
- The API key stays in the server's environment; no response contains it.
- Only .txt, .pdf, .docx and .bpmn, at most 5 MB.
- Host header must be localhost/127.0.0.1 (blocks DNS-rebinding pages).
- Every POST needs the X-Runut-Request header. A page on another site can
  send a plain form POST to localhost (spending the AI quota), but it cannot
  add a custom header: the browser would ask us first, and we never allow it.
- One AI job at a time.
"""

from __future__ import annotations

import dataclasses
import logging
import os
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from clarity.engine import Report, load_config, run_checks
from clarity.parser import BPMNParseError, parse_bpmn
from runut.gemini import WARNING as GEMINI_WARNING
from runut.llm import DEFAULT_CACHE_DIR, RunutError, Settings, settings_from_env
from runut.answers import UserAnswer, answer_sentence, next_answer_id
from runut.pipeline import STEPS, PipelineResult, run_model, run_sop
from runut.questions import ask_gap_questions, gap_ids
from runut.sop import Sentence
from runut.schema import RunutDraft

log = logging.getLogger("runut.web")

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE_SOP = ROOT / "fixtures" / "sop" / "reimbursement.txt"
EXAMPLE_ANSWER = ROOT / "fixtures" / "sop" / "reimbursement.answer.gemini.json"
DEFAULT_STATIC = ROOT / "web" / "dist"
# The saved example answer came from the first real run; it never calls an AI.
EXAMPLE_SETTINGS = Settings(provider="gemini", model="gemini-3.6-flash", effort="high")

MAX_UPLOAD = 5 * 1024 * 1024
SOP_TYPES = (".txt", ".pdf", ".docx")
BPMN_TYPES = (".bpmn",)
GUARD_HEADER = "X-Runut-Request"
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'")


@dataclass
class Step:
    key: str
    state: str = "waiting"       # waiting | running | done | failed
    started: float | None = None
    seconds: float | None = None
    detail: dict = field(default_factory=dict)


@dataclass
class Job:
    id: str
    steps: list[Step]
    state: str = "running"       # running | done | error
    result: dict | None = None
    error: str | None = None

    def on_step(self, key: str, phase: str, detail: dict) -> None:
        step = next(s for s in self.steps if s.key == key)
        if phase == "start":
            step.state, step.started, step.detail = "running", time.monotonic(), dict(detail)
        else:
            step.state, step.detail = "done", step.detail | detail
            step.seconds = round(time.monotonic() - (step.started or time.monotonic()), 2)

    def fail(self, message: str) -> None:
        for s in self.steps:
            if s.state == "running":
                s.state = "failed"
                s.seconds = round(time.monotonic() - (s.started or time.monotonic()), 2)
        self.state, self.error = "error", message

    def to_dict(self) -> dict:
        return {
            "id": self.id, "state": self.state, "error": self.error, "result": self.result,
            "steps": [{"key": s.key, "state": s.state, "seconds": s.seconds, "detail": s.detail} for s in self.steps],
        }


@dataclass
class Analysis:
    """One analysed SOP, kept so the user can answer its gaps."""
    id: str
    filename: str
    sop_sentences: list[Sentence]
    settings: Settings | None   # None: the saved example; answers use the configured provider
    draft: RunutDraft
    result: dict
    answers: list[UserAnswer] = field(default_factory=list)


class AnswerIn(BaseModel):
    gap_id: str = Field(max_length=10)
    question: str = Field(max_length=500)
    answer: str = Field(max_length=500)
    choice: Literal["option", "other"]
    by: str = Field(default="", max_length=80)


def clarity_to_dict(report: Report) -> dict:
    return {
        "score": asdict(report.score) | {"rounded": report.score.rounded, "summary": report.score.summary()},
        "results": [
            {"gid": r.gid, "name": r.name, "nama": r.nama, "category": r.category, "status": r.status.value,
             "partial": r.partial, "violations": [
                 {k: (v if isinstance(v, (str, int, float, type(None))) else str(v)) for k, v in asdict(x).items()}
                 for x in r.violations]}
            for r in report.results
        ],
    }


def _elements(draft: RunutDraft, added: frozenset[str] = frozenset()) -> dict:
    out = {t.id: {"kind": "task", "name": t.name, "actor": t.actor, "actor_inferred": t.actor_inferred,
                  "sources": t.source_sentences} for t in draft.tasks}
    out |= {g.id: {"kind": "gateway", "name": g.question, "actor": None, "actor_inferred": False,
                   "sources": g.source_sentences} for g in draft.gateways}
    out |= {e.id: {"kind": "event", "name": e.name, "actor": None, "actor_inferred": False,
                   "sources": e.source_sentences} for e in draft.events}
    for element_id, info in out.items():
        info["added"] = element_id in added  # drawn by the repair loop, not the AI
    return out


def _result(r: PipelineResult, filename: str, settings: Settings, analysis_id: str,
            score_previous: int | None = None, answers: list[UserAnswer] | None = None) -> dict:
    return {
        "analysis_id": analysis_id, "score_previous": score_previous,
        "answers": [a.to_dict() for a in (r.answers if answers is None else answers)],
        "kind": "sop", "filename": filename, "process_name": r.process_name, "used": r.used,
        "provider": settings.provider, "model": settings.model,
        "sentences": [{"id": s.id, "text": s.text} for s in r.sentences],
        "elements": _elements(r.draft, r.added),
        "gaps": [{"id": gid, "description": g.description, "sources": g.source_sentences, "origin": g.origin,
                  "rule": g.rule, "answered_by": g.answered_by} for gid, g in gap_ids(r.draft.gaps)],
        "dropped": r.dropped,
        "bpmn_xml": r.bpmn_xml,
        "clarity": clarity_to_dict(r.report),
        "clarity_before": clarity_to_dict(r.report_before or r.report),
        "changes": [{"fix": c.fix, "element_id": c.element_id, "pesan": c.pesan, "message": c.message}
                    for c in r.changes],
    }


def _display_name(name: str | None) -> str:
    """Only the last path part, shortened: the uploaded name is untrusted."""
    base = Path(name or "file").name.strip() or "file"
    return base[:100]


async def _read_upload(file: UploadFile, allowed: tuple[str, ...]) -> tuple[bytes, str]:
    filename = _display_name(file.filename)
    if Path(filename).suffix.lower() not in allowed:
        raise HTTPException(415, f"Jenis file tidak didukung. Gunakan: {', '.join(allowed)}.")
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File lebih dari 5 MB.")
    return data, filename


def create_app(
    *,
    cache_dir: Path | None = None,
    client_factory: Callable[[Settings], object] | None = None,
    static_dir: Path | None = DEFAULT_STATIC,
) -> FastAPI:
    cache_dir = Path(cache_dir or os.environ.get("RUNUT_CACHE_DIR") or DEFAULT_CACHE_DIR)
    app = FastAPI(title="Runut", docs_url=None, redoc_url=None, openapi_url=None)
    jobs: dict[str, Job] = {}
    analyses: dict[str, Analysis] = {}
    lock = threading.Lock()

    def keep(analysis: Analysis) -> None:
        with lock:
            analyses[analysis.id] = analysis
            for old in list(analyses)[:-20]:  # keep the last 20 analyses
                analyses.pop(old)

    def new_job(steps) -> Job:
        """A job, if no AI job is running (one at a time)."""
        with lock:
            if any(j.state == "running" for j in jobs.values()):
                raise HTTPException(409, "Masih ada analisis yang berjalan. Tunggu sampai selesai.")
            job = Job(id=uuid.uuid4().hex, steps=[Step(k) for k in steps])
            jobs[job.id] = job
            for old in list(jobs)[:-20]:  # keep the last 20 jobs
                jobs.pop(old)
        return job

    def run_job(job: Job, work) -> None:
        def target():
            try:
                work()
            except (RunutError, ValueError) as exc:
                job.fail(str(exc))
            except Exception:  # never show internals (or secrets in them) to the browser
                log.exception("job %s failed", job.id)
                job.fail("Terjadi kesalahan di server. Lihat log server.")
        threading.Thread(target=target, daemon=True).start()

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if request.method == "POST" and request.headers.get(GUARD_HEADER) != "1":
            return JSONResponse({"detail": "Permintaan ditolak."}, status_code=403)
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > MAX_UPLOAD + 64 * 1024:
            return JSONResponse({"detail": "File lebih dari 5 MB."}, status_code=413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = CSP
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    # Added last, so it runs first: refuse any other host name.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)

    @app.get("/api/config")
    def config():
        try:
            s = settings_from_env()
        except RunutError as exc:
            return {"provider": None, "model": None, "warning": None, "error": str(exc),
                    "max_upload_mb": MAX_UPLOAD // (1024 * 1024), "accept": [*SOP_TYPES, *BPMN_TYPES]}
        return {"provider": s.provider, "model": s.model,
                "warning": GEMINI_WARNING if s.provider == "gemini" else None, "error": None,
                "max_upload_mb": MAX_UPLOAD // (1024 * 1024), "accept": [*SOP_TYPES, *BPMN_TYPES]}

    @app.post("/api/check")
    async def check(file: UploadFile = File(...)):
        data, filename = await _read_upload(file, BPMN_TYPES)
        try:
            model = parse_bpmn(data)
        except BPMNParseError as exc:
            raise HTTPException(422, f"File BPMN tidak bisa dibaca: {exc}") from exc
        report = run_checks(model, load_config())
        lane_name = {lane.id: lane.name for lane in model.lanes}
        return {
            "kind": "bpmn", "filename": filename, "process_name": (model.processes[0].name if model.processes else None)
            or Path(filename).stem, "used": None, "provider": None, "model": None,
            "sentences": [], "gaps": [], "dropped": [],
            "elements": {e.id: {"kind": "task" if e.is_activity else "gateway" if e.is_gateway else "event",
                                "name": e.name, "actor": lane_name.get(e.lane_id), "actor_inferred": False,
                                "added": False, "sources": []}
                         for e in model.elements},
            "bpmn_xml": data.decode("utf-8", errors="replace"),
            "clarity": clarity_to_dict(report),
            "clarity_before": clarity_to_dict(report),
            "changes": [],
        }

    @app.post("/api/generate", status_code=202)
    async def generate(file: UploadFile = File(...), fresh: bool = Form(False)):
        data, filename = await _read_upload(file, SOP_TYPES)
        job = new_job(STEPS)

        def work():
            settings = settings_from_env()
            client = client_factory(settings) if client_factory else None
            r = run_sop(data, filename=filename, settings=settings, cache_dir=cache_dir, fresh=fresh,
                        client=client, on_step=job.on_step)
            result = _result(r, filename, settings, analysis_id=job.id)
            keep(Analysis(id=job.id, filename=filename, sop_sentences=list(r.sentences), settings=settings,
                          draft=r.draft, result=result))
            job.result, job.state = result, "done"

        run_job(job, work)
        return {"job_id": job.id}

    @app.get("/api/jobs/{job_id}")
    def job_status(job_id: str):
        job = jobs.get(job_id)
        if job is None:
            raise HTTPException(404, "Analisis tidak ditemukan.")
        return job.to_dict()

    @app.post("/api/example")
    def example():
        job = Job(id="example", steps=[Step(k) for k in STEPS])
        draft = RunutDraft.model_validate_json(EXAMPLE_ANSWER.read_text(encoding="utf-8"))
        r = run_sop(EXAMPLE_SOP.read_bytes(), filename=EXAMPLE_SOP.name, settings=EXAMPLE_SETTINGS,
                    cache_dir=cache_dir, draft=draft, on_step=job.on_step)
        analysis_id = f"example-{uuid.uuid4().hex[:12]}"
        result = _result(r, EXAMPLE_SOP.name, EXAMPLE_SETTINGS, analysis_id=analysis_id)
        keep(Analysis(id=analysis_id, filename=EXAMPLE_SOP.name, sop_sentences=list(r.sentences),
                      settings=None, draft=r.draft, result=result))
        job.result, job.state = result, "done"
        return job.to_dict()

    def find(analysis_id: str) -> Analysis:
        analysis = analyses.get(analysis_id)
        if analysis is None:
            raise HTTPException(404, "Analisis tidak ditemukan. Muat ulang SOP-nya.")
        return analysis

    @app.get("/api/analyses/{analysis_id}")
    def analysis_status(analysis_id: str):
        return find(analysis_id).result

    @app.post("/api/analyses/{analysis_id}/questions", status_code=202)
    def questions(analysis_id: str):
        analysis = find(analysis_id)
        job = new_job(["ai"])

        def work():
            settings = analysis.settings or settings_from_env()
            job.on_step("ai", "start", {"provider": settings.provider, "model": settings.model})
            client = client_factory(settings) if client_factory else None
            sentences = [*analysis.sop_sentences, *(answer_sentence(a) for a in analysis.answers)]
            qs = ask_gap_questions(analysis.draft.gaps, sentences, settings=settings, cache_dir=cache_dir,
                                   client=client)
            job.on_step("ai", "done", {"questions": len(qs)})
            job.result, job.state = {"questions": [q.model_dump() for q in qs]}, "done"

        run_job(job, work)
        return {"job_id": job.id}

    @app.post("/api/analyses/{analysis_id}/answers", status_code=202)
    def answer(analysis_id: str, body: AnswerIn):
        analysis = find(analysis_id)
        text, question = " ".join(body.answer.split()), " ".join(body.question.split())
        if not text:
            raise HTTPException(422, "Jawaban tidak boleh kosong.")
        done = next((a for a in analysis.answers if a.gap_id == body.gap_id), None)
        if done:  # also when the regenerated model no longer lists that gap
            raise HTTPException(409, f"Celah ini sudah dijawab ({done.id}).")
        gap = dict(gap_ids(analysis.draft.gaps)).get(body.gap_id)
        if gap is None:
            raise HTTPException(404, "Celah tidak ditemukan. Muat ulang daftar celah.")
        if gap.answered_by:
            raise HTTPException(409, f"Celah ini sudah dijawab ({gap.answered_by}).")
        job = new_job(STEPS)

        def work():
            settings = analysis.settings or settings_from_env()
            client = client_factory(settings) if client_factory else None
            new = UserAnswer(id=next_answer_id(analysis.answers), gap_id=body.gap_id,
                             gap_sources=list(gap.source_sentences), gap_origin=gap.origin, gap_rule=gap.rule,
                             gap_description=gap.description, question=question, answer=text,
                             choice=body.choice, by=" ".join(body.by.split()) or "Pengguna",
                             at=datetime.now(timezone.utc).replace(microsecond=0))
            r = run_model(analysis.sop_sentences, filename=analysis.filename, settings=settings,
                          cache_dir=cache_dir, client=client, on_step=job.on_step,
                          answers=[*analysis.answers, new])
            # Stored only now: an answer whose regeneration failed is not kept.
            before = analysis.result["clarity"]["score"]["rounded"]
            d = r.draft
            citing = [{"id": x.id, "name": name, "kind": kind}
                      for kind, items in (("task", d.tasks), ("gateway", d.gateways), ("event", d.events))
                      for x in items if new.id in x.source_sentences
                      for name in [getattr(x, "name", None) or getattr(x, "question", None) or x.id]]
            done = dataclasses.replace(new, score_before=before, score_after=r.report.score.rounded,
                                       elements=tuple(citing))
            result = _result(r, analysis.filename, settings, analysis_id=analysis.id, score_previous=before,
                             answers=[*analysis.answers, done])
            with lock:
                analysis.answers.append(done)
                analysis.draft, analysis.result = r.draft, result
            job.result, job.state = result, "done"

        run_job(job, work)
        return {"job_id": job.id}

    if static_dir and Path(static_dir).is_dir():
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="web")
    return app
