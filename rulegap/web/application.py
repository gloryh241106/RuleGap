"""Dựng ứng dụng FastAPI từ một AppContext (dùng cho main.py và cho test)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from rulegap.app.context import AppContext
from rulegap.app.errors import NotFound, RateLimited, RunNotDone
from rulegap.app.startup import startup
from rulegap.web import routes_public, routes_rules, routes_runs, texts
from rulegap.web.deps import LoginRequired
from rulegap.web.render import render

STATIC = Path(__file__).parent / "static"


def create_app(ctx: AppContext) -> FastAPI:
    """Dựng AppContext không mở CSDL hay pool; chúng mở trong lifespan."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        await ctx.runner.start()
        await startup(ctx)
        try:
            yield
        finally:
            await ctx.runner.stop()
            ctx.db.dispose()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.ctx = ctx
    _add_session(app, ctx)
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    for module in (routes_public, routes_rules, routes_runs):
        app.include_router(module.router)
    _add_handlers(app)
    return app


def _add_session(app: FastAPI, ctx: AppContext) -> None:
    """Cookie có ký, HttpOnly, SameSite=Lax, Secure trên HTTPS, 7 ngày (architecture 8.2)."""
    settings = ctx.settings
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.session_secret,
        max_age=settings.session_max_age_seconds,
        same_site="lax",
        https_only=settings.cookie_secure,
    )


def _add_handlers(app: FastAPI) -> None:
    @app.exception_handler(NotFound)
    async def not_found(request: Request, exc: NotFound) -> Response:
        return render(request, "message.html", 404, message=texts.NOT_FOUND)

    @app.exception_handler(RateLimited)
    async def rate_limited(request: Request, exc: RateLimited) -> Response:
        return render(request, "message.html", 429, message=texts.N9_3)

    @app.exception_handler(LoginRequired)
    async def login_required(request: Request, exc: LoginRequired) -> Response:
        return RedirectResponse(f"/login?next={exc.next_url}", status_code=303)

    @app.exception_handler(RunNotDone)
    async def run_not_done(request: Request, exc: RunNotDone) -> Response:
        return render(request, "message.html", 409, message=texts.RUN_FAILED)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> Response:
        message = texts.NOT_FOUND if exc.status_code == 404 else "Yêu cầu không hợp lệ."
        return render(request, "message.html", exc.status_code, message=message)
