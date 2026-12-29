"""ApplySharp API."""

import logging
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import unquote

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .ai import AIClient, AIError, Analysis, Application, GeminiClient
from .checks import confirmed_terms, find_banned, keyword_coverage, unsupported_numbers, unsupported_terms
from .config import Settings, load_settings
from .documents import DocumentError, extract_text, to_docx
from .prompts import analysis_prompt, generation_prompt
from .research import Researcher
from .security import RateLimiter, SessionStore, client_ip, password_matches

log = logging.getLogger("applysharp")
MAX_CV_CHARS = 30_000
MAX_JD_CHARS = 15_000
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

ShortText = Annotated[str, Form(min_length=1, max_length=200)]


class GenerateRequest(BaseModel):
    session_id: str = Field(max_length=64)
    answers: dict[str, Annotated[str, Field(max_length=3000)]] = Field(default_factory=dict, max_length=20)


class DocxRequest(BaseModel):
    text: str = Field(min_length=1, max_length=60_000)
    kind: Literal["cv", "cover-letter"] = "cv"


async def _read_upload(file: UploadFile, label: str, settings: Settings) -> str:
    limit = settings.max_file_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"{label} is larger than {settings.max_file_mb} MB.")
    try:
        text = await run_in_threadpool(extract_text, file.filename or "", data, label)
    except DocumentError as e:
        raise HTTPException(400, str(e)) from e
    if len(text) > MAX_CV_CHARS:
        raise HTTPException(400, f"{label} is too long ({len(text):,} characters, limit {MAX_CV_CHARS:,}).")
    return text


def _finalise_analysis(analysis: Analysis, sources: list[dict[str, str]]) -> Analysis:
    """Number the questions and drop any source link that research did not return."""
    urls = {s["url"] for s in sources}
    return analysis.model_copy(update={
        "keywords": list(dict.fromkeys(k.strip() for k in analysis.keywords if k.strip()))[:20],
        "questions": [q.model_copy(update={"id": f"q{i}"}) for i, q in enumerate(analysis.questions[:8], 1)],
        "heads_up_tips": [t if t.source_url in urls else t.model_copy(update={"source_url": ""})
                          for t in analysis.heads_up_tips],
    })


def create_app(settings: Settings, ai: AIClient, researcher: Researcher) -> FastAPI:
    analyses = RateLimiter([(settings.analyses_per_hour, 3600), (settings.analyses_per_day, 86400)])
    bad_logins = RateLimiter([(10, 900)])
    sessions = SessionStore(settings.session_ttl)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if not settings.app_password:
            log.warning("APP_PASSWORD is empty: anyone who can reach this server can use your API keys")
        yield
        if isinstance(ai, GeminiClient):
            await ai.close()

    app = FastAPI(title="ApplySharp", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.allowed_origins),
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type", "X-App-Password"])

    def ip_of(request: Request) -> str:
        return client_ip(request, settings.trusted_proxy_hops)

    def require_password(request: Request, x_app_password: Annotated[str, Header()] = "") -> None:
        if not settings.app_password:
            return
        ip = ip_of(request)
        if bad_logins.exceeded(ip):
            raise HTTPException(429, "Too many wrong passwords. Try again in 15 minutes.")
        if not password_matches(unquote(x_app_password), settings.app_password):
            bad_logins.hit(ip)
            raise HTTPException(401, "Wrong password.")

    guarded = [Depends(require_password)]

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/config")
    def config() -> dict[str, object]:
        return {"password_required": bool(settings.app_password), "max_file_mb": settings.max_file_mb,
                "max_job_description": MAX_JD_CHARS, "research_enabled": researcher.enabled}

    @app.post("/api/login", dependencies=guarded)
    def login() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/analyze", dependencies=guarded)
    async def analyze(
        request: Request, company: ShortText, role: ShortText, location: ShortText,
        job_description: Annotated[str, Form(min_length=100, max_length=MAX_JD_CHARS)],
        cv_file: Annotated[UploadFile, File()],
        linkedin_file: Annotated[UploadFile | None, File()] = None,
    ) -> dict[str, object]:
        ip = ip_of(request)
        if analyses.exceeded(ip):
            raise HTTPException(429, f"Limit reached: {settings.analyses_per_hour} analyses per hour, "
                                     f"{settings.analyses_per_day} per day.")
        cv_text = await _read_upload(cv_file, "Your CV", settings)
        linkedin_text = await _read_upload(linkedin_file, "The LinkedIn file", settings) if linkedin_file else ""

        analyses.hit(ip)
        ctx: dict[str, object] = {
            "company": company.strip(), "role": role.strip(), "location": location.strip(),
            "job_description": job_description.strip(), "cv_text": cv_text, "linkedin_text": linkedin_text,
            "sources": await researcher.gather(company, role, location),
        }
        try:
            raw = await ai.generate(analysis_prompt(ctx), Analysis)
        except AIError as e:
            analyses.refund(ip)
            raise HTTPException(502, str(e)) from e

        analysis = _finalise_analysis(raw, ctx["sources"])
        session_id = sessions.create({**ctx, "analysis": analysis})
        return {"session_id": session_id, **analysis.model_dump(exclude={"top_priorities"}),
                "ai_words_detected": find_banned(cv_text),
                "keyword_coverage": keyword_coverage(analysis.keywords, cv_text)}

    @app.post("/api/generate", dependencies=guarded)
    async def generate(body: GenerateRequest) -> dict[str, object]:
        ctx = sessions.take(body.session_id)
        if ctx is None:
            raise HTTPException(404, "This session has expired. Please upload your CV again.")
        analysis: Analysis = ctx["analysis"]
        answers = [(q.question, a) for q in analysis.questions if (a := body.answers.get(q.id, "").strip())]
        try:
            result = await ai.generate(generation_prompt(ctx, answers), Application)
        except BaseException as e:  # including a client that disconnects
            sessions.restore(body.session_id, ctx)
            if isinstance(e, AIError):
                raise HTTPException(502, str(e)) from e
            raise

        own_words = "\n".join([ctx["cv_text"], ctx["linkedin_text"], *(a for _, a in answers)])
        own_skills = "\n".join([own_words, *confirmed_terms(analysis.keywords, answers)])
        cvs = f"{result.cv_ats_version}\n{result.cv_human_version}"
        documents = f"{cvs}\n{result.cover_letter}"
        before = find_banned(ctx["cv_text"])
        after = find_banned(cvs)
        return {
            "output": result.model_dump(),
            "checks": {
                "unsupported_numbers": unsupported_numbers(documents, own_words),
                "unsupported_skills": unsupported_terms(analysis.keywords, documents, own_skills),
                "coverage_before": keyword_coverage(analysis.keywords, ctx["cv_text"]),
                "coverage_after": keyword_coverage(analysis.keywords, result.cv_ats_version),
                "ai_words_removed": [w for w in before if w not in after],
                "ai_words_remaining": after,
            },
        }

    @app.post("/api/docx", dependencies=guarded)
    def docx(body: DocxRequest) -> Response:
        return Response(to_docx(body.text), media_type=DOCX_TYPE,
                        headers={"Content-Disposition": f'attachment; filename="{body.kind}.docx"'})

    if settings.static_dir:
        if not (Path(settings.static_dir) / "index.html").is_file():
            raise ValueError(f"STATIC_DIR has no index.html: {settings.static_dir}")
        app.mount("/", StaticFiles(directory=settings.static_dir, html=True))
    return app


def build() -> FastAPI:
    """Entry point: uvicorn app.main:build --factory"""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        settings = load_settings()
    except ValueError as e:
        log.error("%s", e)
        sys.exit(1)
    ai = GeminiClient(settings.gemini_api_key, settings.gemini_models,
                      settings.gemini_base_url, settings.gemini_timeout, hedge=settings.gemini_hedge)
    return create_app(settings, ai, Researcher(settings.tavily_api_key))
