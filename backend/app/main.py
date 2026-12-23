"""FastAPI application factory."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.deps import get_user
from app.api.routes import analytics, auth, categories, conversations, demo, emails, feedback, gmail, health, simulation, workflows
from app.config import Settings, get_settings
from app.container import Container
from app.core.exceptions import PriorixError
from app.core.logging_config import configure_logging
from app.middleware import LocalOnly, RequestSizeLimit, SafeHeaders, SameSiteWrites
from app.schemas.common import ErrorResponse

logger = logging.getLogger("priorix")
API_PREFIX = "/api/v1"


def _error(status: int, code: str, message: str, details=None) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message, "details": details}})


def _register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(PriorixError)
    async def _domain(_: Request, exc: PriorixError):
        return _error(exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        # Submitted values are left out: they may contain confidential email text.
        details = [{"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]} for e in exc.errors()]
        return _error(422, "validation_error", "Request validation failed", details)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: HTTPException):
        return _error(exc.status_code, "not_found" if exc.status_code == 404 else "http_error", str(exc.detail))

    @app.exception_handler(SQLAlchemyError)
    async def _database(_: Request, exc: SQLAlchemyError):
        logger.error("Database error: %s", exc.__class__.__name__)
        return _error(500, "database_error", "A database error occurred; the change was rolled back")

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception):
        logger.error("Unhandled %s", exc.__class__.__name__, exc_info=exc)
        return _error(500, "internal_error", "An unexpected error occurred")


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.container = container or Container(settings)
        if not app.state.container.started:
            await run_in_threadpool(app.state.container.start)
        app.state.container.gmail.start()
        yield
        await run_in_threadpool(app.state.container.stop)

    app = FastAPI(
        title=settings.app_name, version="1.0.0", lifespan=lifespan,
        description="Email classification, extraction, explainable priority and workflow recommendations. "
                    "Every route except health and accounts needs a signed-in user, and returns only that user's data.",
        responses={code: {"model": ErrorResponse} for code in (422, 500)},
    )
    if container is not None and container.started:  # ready before any start-up event, which some hosts never send
        app.state.container = container
    _register_error_handlers(app)
    app.add_middleware(RequestSizeLimit, max_bytes=settings.max_request_bytes)
    app.add_middleware(SafeHeaders)
    app.add_middleware(SameSiteWrites, origins=settings.cors_origins)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                       allow_methods=["GET", "POST", "PATCH"], allow_headers=["Content-Type", "Accept"])
    if settings.local_only:
        app.add_middleware(LocalOnly)
    app.include_router(health.router)
    app.include_router(auth.router, prefix=API_PREFIX)
    app.include_router(demo.router, prefix=API_PREFIX)
    app.include_router(gmail.router, prefix=API_PREFIX)  # its callback answers signed-out browsers with a redirect
    for module in (emails, conversations, categories, workflows, feedback, analytics, simulation):
        app.include_router(module.router, prefix=API_PREFIX, dependencies=[Depends(get_user)], responses={401: {"model": ErrorResponse}})
    return app


def __getattr__(name: str):
    """`app.main:app` for uvicorn, created only when it is asked for."""
    if name == "app":
        globals()["app"] = create_app()
        return globals()["app"]
    raise AttributeError(name)
