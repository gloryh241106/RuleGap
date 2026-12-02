"""Phần chung của route: ngữ cảnh, người đăng nhập, CSRF, IP, giới hạn IP (architecture 8)."""

from __future__ import annotations

import secrets
from typing import Any

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import FormData

from rulegap.app import auth
from rulegap.app.context import AppContext

SESSION_ACCOUNT = "account_id"
SESSION_CSRF = "csrf"


class LoginRequired(Exception):
    """F1.4: chưa đăng nhập thì chuyển tới đăng nhập."""

    def __init__(self, next_url: str):
        super().__init__(next_url)
        self.next_url = next_url


def ctx_of(request: Request) -> AppContext:
    return request.app.state.ctx


def principal_of(request: Request) -> auth.Principal | None:
    if hasattr(request.state, "principal"):
        return request.state.principal
    account_id = request.session.get(SESSION_ACCOUNT)
    principal = auth.current(ctx_of(request), account_id)
    if account_id is not None and principal is None:
        request.session.pop(SESSION_ACCOUNT, None)
    request.state.principal = principal
    return principal


def require_login(request: Request) -> auth.Principal:
    principal = principal_of(request)
    if principal is None:
        raise LoginRequired(request.url.path)
    return principal


def csrf_token(request: Request) -> str:
    token = request.session.get(SESSION_CSRF)
    if token is None:
        token = secrets.token_urlsafe(32)
        request.session[SESSION_CSRF] = token
    return token


async def read_form(request: Request) -> FormData:
    """Mọi form thay đổi dữ liệu mang mã chống CSRF trong trường ẩn hoặc header (8.2)."""
    form = await request.form()
    sent = form.get("csrf_token") or request.headers.get("X-CSRF-Token")
    expected = request.session.get(SESSION_CSRF)
    if not expected or not isinstance(sent, str) or not secrets.compare_digest(sent, expected):
        raise HTTPException(status_code=403)
    return form


def client_ip(request: Request) -> str:
    """IP từ X-Forwarded-For do proxy đặt: phần tử cuối là địa chỉ proxy thấy (8.3)."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def limit(request: Request) -> None:
    """Thao tác bị giới hạn (architecture 8.3): RateLimited → 429 ở handler chung."""
    auth.check_rate(ctx_of(request), client_ip(request))


async def call(fn: Any, *args: Any, **kwargs: Any) -> Any:
    """Use case đồng bộ (SQLite, Argon2) chạy ngoài vòng sự kiện."""
    return await run_in_threadpool(fn, *args, **kwargs)
