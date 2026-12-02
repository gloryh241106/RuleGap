"""Trang đầu, mẫu, đăng nhập, đăng ký, kiểm tra còn sống."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse, Response

from rulegap.app import auth, health, runs, samples, versions
from rulegap.app.codec import capabilities_from
from rulegap.app.errors import InvalidCredentials, InvalidUsername, UsernameTaken, WeakPassword
from rulegap.web import texts
from rulegap.web.deps import (
    SESSION_ACCOUNT,
    SESSION_CSRF,
    call,
    ctx_of,
    limit,
    principal_of,
    read_form,
)
from rulegap.web.render import render

router = APIRouter()


def see_other(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


def safe_next(value: object) -> str:
    """Chỉ chuyển hướng trong trang, tránh chuyển hướng mở."""
    url = value if isinstance(value, str) else "/"
    return url if url.startswith("/") and not url.startswith("//") else "/"


def capabilities_of(form: object) -> frozenset:
    """Năng lực bật từ hộp chọn của form (F5.9)."""
    values = form.getlist("capability") if hasattr(form, "getlist") else []
    return capabilities_from(v for v in values if v in texts.CAPABILITIES)


@router.get("/", response_class=HTMLResponse)
async def index(request: Request) -> Response:
    ctx = ctx_of(request)
    principal = principal_of(request)
    mine = await call(versions.my_rulesets, ctx, principal) if principal else ()
    return render(request, "index.html", samples=await call(samples.list_samples, ctx), mine=mine)


@router.post("/samples/{ruleset_id}/run")
async def run_sample(request: Request, ruleset_id: int) -> Response:
    form = await read_form(request)
    limit(request)
    run_id = await call(runs.start_sample_run, ctx_of(request), ruleset_id, capabilities_of(form))
    return see_other(f"/runs/{run_id}")


@router.get("/health")
async def healthcheck(request: Request) -> Response:
    ok = await call(health.healthy, ctx_of(request))
    return PlainTextResponse("ok" if ok else "unhealthy", status_code=200 if ok else 503)


# --- Tài khoản (F11) ----------------------------------------------------------------------


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request) -> Response:
    return render(request, "login.html", next=safe_next(request.query_params.get("next")))


@router.post("/login")
async def login(request: Request) -> Response:
    form = await read_form(request)
    limit(request)
    username, password = str(form.get("username", "")), str(form.get("password", ""))
    next_url = safe_next(form.get("next"))
    try:
        principal = await call(auth.login, ctx_of(request), username, password)
    except InvalidCredentials:
        return render(
            request, "login.html", 400, next=next_url, error=texts.LOGIN_FAILED, username=username
        )
    _sign_in(request, principal.account_id)
    return see_other(next_url)


@router.get("/register", response_class=HTMLResponse)
async def register_page(request: Request) -> Response:
    return render(request, "register.html")


@router.post("/register")
async def register(request: Request) -> Response:
    form = await read_form(request)
    limit(request)
    username, password = str(form.get("username", "")), str(form.get("password", ""))
    try:
        principal = await call(auth.register, ctx_of(request), username, password)
    except (InvalidUsername, WeakPassword, UsernameTaken) as err:
        error = {
            InvalidUsername: texts.USERNAME_INVALID,
            WeakPassword: texts.PASSWORD_WEAK,
            UsernameTaken: texts.USERNAME_TAKEN,
        }[type(err)]
        return render(request, "register.html", 400, error=error, username=username)
    _sign_in(request, principal.account_id)
    return see_other("/")


@router.post("/logout")
async def logout(request: Request) -> Response:
    await read_form(request)
    request.session.clear()
    return see_other("/")


def _sign_in(request: Request, account_id: int) -> None:
    # Đổi mã CSRF khi đổi người dùng để mã cũ không dùng tiếp được.
    request.session.clear()
    request.session[SESSION_ACCOUNT] = account_id
    request.session.pop(SESSION_CSRF, None)
