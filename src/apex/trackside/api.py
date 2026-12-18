"""Private FastAPI service behind the Next.js Trackside route handlers."""
import os
from contextlib import asynccontextmanager
from hmac import compare_digest
from typing import Annotated

from fastapi import FastAPI, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.middleware.gzip import GZipMiddleware

from . import models as m
from . import operations
from .config import Config
from .jobs import ServiceError
from .service import ROOT, Service
from .storage import digest

SID = Annotated[str, Path(min_length=1, max_length=120)]
ID = Annotated[str, Path(min_length=1, max_length=120)]


def wrap(payload, status=200, *, request=None, revision=None):
    source = getattr(payload, "provenance", None)
    revision = revision or (source.input_fingerprint if source else digest(payload.model_dump(
        mode="json")))
    data = m.Envelope[type(payload)](revision=revision, data=payload)
    tag = f'"{digest(data.model_dump(mode="json"))}"' if request and request.method == "GET" else None
    headers = {"Cache-Control": "private, no-store"}
    if tag:
        headers["ETag"] = tag
    if tag and request.headers.get("if-none-match") == tag:
        from fastapi import Response
        return Response(status_code=304, headers=headers)
    if isinstance(payload, m.Job) and payload.retry_after_ms is not None:
        headers["Retry-After"] = str(max(1, (payload.retry_after_ms + 999) // 1000))
    return JSONResponse(data.model_dump(mode="json"), status_code=status, headers=headers)


def create_app(config: Config | None = None, *, access_key: str | None = None,
               service: Service | None = None):
    config = config or Config.from_env()
    access_key = access_key or os.getenv("TRACKSIDE_ACCESS_KEY")
    if config.real_data and not access_key:
        raise ValueError("TRACKSIDE_ACCESS_KEY is required when serving real data.")
    admin = os.getenv("TRACKSIDE_ADMIN_KEY", "")
    if config.production:
        for key in (access_key, admin):
            if not key or len(key) < 32 or not key.isascii() or not key.isprintable() or " " in key:
                raise ValueError("Production requires two independent server keys of 32+ characters.")
        if compare_digest(admin, access_key):
            raise ValueError("Use a distinct TRACKSIDE_ADMIN_KEY.")
    svc = service or Service(config)

    @asynccontextmanager
    async def lifespan(_):
        svc.start()
        stop = None
        try:
            if config.production:
                operations.prune(config.storage)
                stop = operations.supervise(svc.jobs)
            yield
        finally:
            svc.close()
            if stop:
                stop.set()

    app = FastAPI(title="Project APEX Trackside", version="1", lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.state.trackside = svc
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    app.add_middleware(operations.RequestLimit)

    @app.get("/readyz")
    def ready():
        ready = bool(config.real_data and svc.provider.summaries
                     and operations.has_space(config.storage) and not svc.jobs.stalled())
        return JSONResponse({"ready": ready}, status_code=200 if ready else 503,
                            headers={"Cache-Control": "no-store"})

    def failure(status, error):
        body = m.Failure(error=error)
        return JSONResponse(body.model_dump(mode="json"), status_code=status,
                            headers={"Cache-Control": "private, no-store"})

    @app.middleware("http")
    async def private_boundary(request, forward):
        if request.scope["path"].startswith(f"{ROOT}/"):
            supplied = request.headers.get("x-trackside-key", "")
            valid = access_key and compare_digest(supplied.encode(), access_key.encode())
            if not config.real_data or not valid:
                return failure(403, m.ErrorDetail(code="real_data_disabled",
                                                message="Private Trackside data access is disabled."))
            if config.production:
                privileged = (request.method == "DELETE"
                              or request.scope["path"].rstrip("/") == f"{ROOT}/catalog/refresh")
                token = request.headers.get("x-trackside-admin", "")
                if privileged and not compare_digest(token.encode(), admin.encode()):
                    return failure(403, m.ErrorDetail(code="admin_required",
                                                      message="Operator access required."))
                if request.method == "POST" and not operations.has_space(config.storage):
                    return failure(503, m.ErrorDetail(code="storage_full", retryable=True,
                                                      message="Storage temporarily unavailable."))
        return await forward(request)

    @app.exception_handler(ServiceError)
    async def handle_error(_request, exc):
        return failure(exc.status, exc.detail)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(_request, exc):
        where = {}
        for item in exc.errors():
            loc = ".".join(str(x) for x in item["loc"])
            where[loc] = item["type"]
        return failure(400, m.ErrorDetail(code="invalid_request",
                                         message="Check the Trackside request parameters.",
                                         details=where))

    @app.exception_handler(HTTPException)
    async def handle_http(_request, exc):
        return failure(exc.status_code, m.ErrorDetail(code="http_error", message=str(exc.detail)))

    @app.get(f"{ROOT}/catalog", response_model=m.Envelope[m.Catalogue])
    def catalog(request: Request):
        return wrap(svc.provider.catalogue(), request=request)

    @app.post(f"{ROOT}/catalog/refresh", status_code=202, response_model=m.Envelope[m.Job])
    def refresh():
        return wrap(svc.refresh(), 202)

    @app.get(f"{ROOT}/sessions/{{sid}}", response_model=m.Envelope[m.SessionDetails])
    def session(request: Request, sid: SID):
        return wrap(svc.details(sid), request=request)

    @app.post(f"{ROOT}/sessions/{{sid}}/prepare",
              response_model=m.Envelope[m.SessionDetails] | m.Envelope[m.Job],
              responses={202: {"model": m.Envelope[m.Job]}})
    def prepare(sid: SID):
        data = svc.prepare(sid)
        revision = svc.jobs.revision(data.job_id) if isinstance(data, m.Job) else None
        return wrap(data, 202 if isinstance(data, m.Job) else 200, revision=revision)

    @app.get(f"{ROOT}/sessions/{{sid}}/comparison", response_model=m.Envelope[m.Comparison])
    def get_comparison(request: Request, sid: SID, selection: Annotated[m.Selection, Query()]):
        return wrap(svc.comparison(sid, selection), request=request)

    @app.post(f"{ROOT}/sessions/{{sid}}/comparison",
              response_model=m.Envelope[m.Comparison] | m.Envelope[m.Job],
              responses={202: {"model": m.Envelope[m.Job]}})
    def start_comparison(sid: SID, selection: m.Selection):
        data = svc.request(sid, selection)
        revision = svc.jobs.revision(data.job_id) if isinstance(data, m.Job) else None
        return wrap(data, 202 if isinstance(data, m.Job) else 200, revision=revision)

    @app.get(f"{ROOT}/references/{{ident}}", response_model=m.Envelope[m.Reference])
    def reference(request: Request, ident: ID):
        return wrap(svc.reference(ident), request=request)

    @app.get(f"{ROOT}/comparisons/{{ident}}/series", response_model=m.Envelope[m.Series])
    def get_series(request: Request, ident: ID, axis: m.Axis):
        return wrap(svc.series(ident, axis), request=request)

    @app.get(f"{ROOT}/comparisons/{{ident}}/zones/{{zone}}", response_model=m.Envelope[m.Observations])
    def observations(request: Request, ident: ID, zone: Annotated[int, Path(ge=1)]):
        data = svc.observations(ident, zone)
        revision = svc.reference(data.reference_id).provenance.input_fingerprint
        return wrap(data, request=request, revision=revision)

    @app.get(f"{ROOT}/jobs/{{ident}}", response_model=m.Envelope[m.Job])
    def job(ident: ID):
        value = svc.jobs.get(ident)
        revision = svc.jobs.revision(ident)
        return wrap(value, revision=revision)

    @app.delete(f"{ROOT}/jobs/{{ident}}", response_model=m.Envelope[m.Job])
    def cancel(ident: ID):
        value = svc.jobs.cancel(ident)
        revision = svc.jobs.revision(ident)
        return wrap(value, revision=revision)

    return app


def production_app():
    """Dedicated VM entry point. Never silently fall back to the disabled local app."""
    if os.getenv("TRACKSIDE_ENV") != "production":
        raise ValueError("TRACKSIDE_ENV=production is required by the production launcher.")
    return create_app()
