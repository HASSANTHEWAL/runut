"""Web API for the Runut + Clarity demo (FastAPI), served on localhost only.

    GET  /api/config        provider, model, free-tier warning; never the key
    POST /api/check         .bpmn -> Clarity report
    POST /api/generate      SOP (.txt/.pdf/.docx) -> job id (AI may take 1-2 min)
    GET  /api/jobs/{id}     the job's four steps, then the result
    POST /api/example       the saved example answer, at once, no AI call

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

import logging
import os
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from clarity.engine import Report, load_config, run_checks
from clarity.parser import BPMNParseError, parse_bpmn
from runut.gemini import WARNING as GEMINI_WARNING
from runut.llm import DEFAULT_CACHE_DIR, RunutError, Settings, settings_from_env
from runut.pipeline import STEPS, PipelineResult, run_sop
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


def _result(r: PipelineResult, filename: str, settings: Settings) -> dict:
    return {
        "kind": "sop", "filename": filename, "process_name": r.process_name, "used": r.used,
        "provider": settings.provider, "model": settings.model,
        "sentences": [{"id": s.id, "text": s.text} for s in r.sentences],
        "elements": _elements(r.draft, r.added),
        "gaps": [{"description": g.description, "sources": g.source_sentences, "origin": g.origin, "rule": g.rule}
                 for g in r.draft.gaps],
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
    lock = threading.Lock()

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

    def _work(job: Job, data: bytes, filename: str, fresh: bool) -> None:
        try:
            settings = settings_from_env()
            client = client_factory(settings) if client_factory else None
            r = run_sop(data, filename=filename, settings=settings, cache_dir=cache_dir, fresh=fresh,
                        client=client, on_step=job.on_step)
            job.result, job.state = _result(r, filename, settings), "done"
        except (RunutError, ValueError) as exc:
            job.fail(str(exc))
        except Exception:  # never show internals (or secrets in them) to the browser
            log.exception("job %s failed", job.id)
            job.fail("Terjadi kesalahan di server. Lihat log server.")

    @app.post("/api/generate", status_code=202)
    async def generate(file: UploadFile = File(...), fresh: bool = Form(False)):
        data, filename = await _read_upload(file, SOP_TYPES)
        with lock:
            if any(j.state == "running" for j in jobs.values()):
                raise HTTPException(409, "Masih ada analisis yang berjalan. Tunggu sampai selesai.")
            job = Job(id=uuid.uuid4().hex, steps=[Step(k) for k in STEPS])
            jobs[job.id] = job
            for old in list(jobs)[:-20]:  # keep the last 20 jobs
                jobs.pop(old)
        threading.Thread(target=_work, args=(job, data, filename, fresh), daemon=True).start()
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
        job.result, job.state = _result(r, EXAMPLE_SOP.name, EXAMPLE_SETTINGS), "done"
        return job.to_dict()

    if static_dir and Path(static_dir).is_dir():
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="web")
    return app
